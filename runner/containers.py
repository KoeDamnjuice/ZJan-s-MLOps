"""Docker task runtime, independent of training frameworks and project images."""
import json
import hashlib
import os
from pathlib import Path
import subprocess

LIBRARY = Path(os.environ.get('MLOPS_IMAGE_LIBRARY', '/data/ardic/storage/images'))

def docker(*args):
    result = subprocess.run(['docker', *args], capture_output=True, text=True, timeout=30)
    if result.returncode: raise ValueError(result.stderr.strip() or result.stdout.strip() or 'Docker 操作失败')
    return result.stdout.strip()

def inventory():
    images=[]
    for line in docker('image','ls','--no-trunc','--format','{{json .}}').splitlines():
        item=json.loads(line)
        if item['Repository']=='<none>': continue
        images.append({'reference':item['Repository']+':'+item['Tag'],'id':item['ID'],'size':item['Size']})
    networks=[]
    for line in docker('network','ls','--format','{{json .}}').splitlines():
        item=json.loads(line)
        if item['Driver'] in ('bridge','null'): networks.append(item['Name'])
    archives=[]
    if LIBRARY.is_dir():
        archives=[p.name for p in sorted(LIBRARY.iterdir()) if p.is_file() and p.name.endswith(('.tar','.tar.gz','.tgz'))]
    return {'images':images,'networks':networks,'library':str(LIBRARY),'archives':archives}

def settings(value, override=None):
    from runtime import resolve, legacy_view
    result = legacy_view(resolve(value, override))
    info = json.loads(docker('image', 'inspect', result['image']))[0]
    network = json.loads(docker('network', 'inspect', result['network']))[0]
    if network['Driver'] not in ('bridge', 'null'):
        raise ValueError('请选择 bridge 网络或 none')
    return result, info['Id']


def create_command(desc, image_id, job, run_id):
    repo=Path(desc['repository']).resolve()
    entry=(repo/desc['entrypoint']).resolve().relative_to(repo).as_posix()
    executable='bash' if entry.endswith('.sh') else 'python' if entry.endswith('.py') else '/workspace/'+entry
    command=['docker','create','--name','mlops-job-'+run_id,'--label','mlops.owner=task-runner',
             '--label','mlops.repository='+hashlib.sha256(str(repo).encode()).hexdigest(),
             '--label','mlops.run_id='+run_id,'--init','--user',f'{os.getuid()}:{os.getgid()}',
             '--workdir',desc.get('workdir','/workspace'),'--network',desc['network'],'--shm-size',desc['shm_size'],
             '--env','HOME=/tmp','--env','PYTHONUNBUFFERED=1',
             '--env','MLOPS_RUN_ID='+run_id,'--env','MLOPS_CONFIG_FILE=/mlops-run/config.json',
             '--env','MLOPS_RESULT_FILE=/mlops-run/result.json',
             '--mount',f'type=bind,src={repo},dst=/workspace',
             '--mount',f'type=bind,src={job.resolve()},dst=/mlops-run',
             '--entrypoint',executable]
    if desc['gpus']:
        command+=['--gpus','all' if desc['gpus']=='all' else '"device='+desc['gpus']+'"']
    for key, flag in [('cpus','--cpus'), ('memory','--memory')]:
        if desc.get(key) is not None: command += [flag, str(desc[key])]
    for key, value in sorted(desc.get('env', {}).items()):
        command += ['--env', key+'='+value]
    for mount in desc['mounts']:
        command+=['--mount',f'type=bind,src={mount["source"]},dst={mount["target"]}'+(',readonly' if mount['read_only'] else '')]
    command.append(image_id)
    if entry.endswith(('.sh','.py')): command.append('/workspace/'+entry)
    command.append('/mlops-run/config.json')
    return command

def execute(desc, image_id, job, run_id, status, persist):
    # Never pull implicitly, and never resolve a mutable tag after submission.
    from runtime import validate, policy, legacy_view, resolve, validate_code_mount
    validate_code_mount(Path(desc['repository']).resolve(strict=True))
    # Recheck mount realpaths/policy immediately before Docker creation.
    resolved = validate(desc['runtime'], policy()['mount_allowlist']) if 'runtime' in desc else resolve(desc)
    if 'runtime' in desc and resolved != desc['runtime']:
        raise ValueError('挂载源发生改变，请重新提交任务')
    desc = dict(desc, **legacy_view({k:v for k,v in resolved.items() if k != 'gpus'}))
    docker('image','inspect',image_id)
    network = json.loads(docker('network','inspect',desc['network']))[0]
    if network['Driver'] not in ('bridge', 'null'):
        raise ValueError('请选择 bridge 网络或 none')
    repo_key=hashlib.sha256(str(Path(desc['repository']).resolve()).encode()).hexdigest()
    if docker('ps','--quiet','--filter','label=mlops.repository='+repo_key):
        raise ValueError('该仓库仍有运行中的任务容器，请先核验现有任务')
    command=create_command(desc,image_id,job,run_id)
    from generic import save
    save(job/'resolved-runtime.json', {k:v for k,v in resolved.items() if k != 'gpus'})
    save(job/'container-command.json',{'argv':command,'image_id':image_id})
    container=None
    try:
        result=subprocess.run(command,capture_output=True,text=True)
        if result.returncode: raise ValueError(result.stderr.strip())
        container=result.stdout.strip()
        status.update(container_id=container,image=desc['image'],image_id=image_id)
        persist()
        with (job/'output.log').open('wb') as log:
            transport=subprocess.call(['docker','start','--attach',container],stdout=log,stderr=subprocess.STDOUT)
        inspect=json.loads(docker('inspect',container))[0]
        state=inspect['State']
        save(job/'container-state.json',state)
        if state['Running']:
            status.update(state='interrupted',error='Docker 连接已断开，容器仍在运行；保留容器供核验')
            return 1
        if state['Status']=='created': raise ValueError('容器未启动，请查看日志：'+str(transport))
        rc=state['ExitCode']
        status.update(state='succeeded' if rc==0 else 'failed',exit_code=rc,oom_killed=state.get('OOMKilled',False))
        if state.get('Error'):status['error']=state['Error']
        return rc
    finally:
        if container:
            try:
                details=json.loads(docker('inspect',container))[0]
                if not details['State']['Running'] and details['Config']['Labels'].get('mlops.run_id')==run_id:
                    docker('rm',container)
                    status['container_removed']=True
                else:status['container_removed']=False
            except (ValueError,OSError) as error:status['cleanup_warning']=str(error)
