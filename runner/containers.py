"""Docker task runtime, independent of training frameworks and project images."""
import json
import hashlib
import os
from pathlib import Path, PurePosixPath
import re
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

def settings(value):
    result={k:value.get(k,default) for k,default in [('image',''),('gpus',''),('network','bridge'),('shm_size','1g'),('mounts',[])]}
    for key in ('image','gpus','network','shm_size'):
        if not isinstance(result[key],str): raise ValueError(key+' 必须为文本')
    if not result['image'] or result['image'].startswith('-'): raise ValueError('请选择已加载的 Docker 镜像')
    info=json.loads(docker('image','inspect',result['image']))[0]
    if result['gpus'] and not re.fullmatch(r'all|\d+(,\d+)*',result['gpus']): raise ValueError('GPU 填编号如 0 或 0,1；留空表示 CPU')
    if result['gpus'] not in ('','all') and len(set(result['gpus'].split(',')))!=len(result['gpus'].split(',')):
        raise ValueError('GPU 编号不能重复')
    if not re.fullmatch(r'[1-9]\d*[kKmMgG]',result['shm_size']): raise ValueError('共享内存示例：1g、4g、16g')
    network=json.loads(docker('network','inspect',result['network']))[0]
    if network['Driver'] not in ('bridge','null'): raise ValueError('请选择 bridge 网络或 none')
    if not isinstance(result['mounts'],list) or len(result['mounts'])>20: raise ValueError('挂载须为数组，最多 20 项')
    mounts=[]
    for item in result['mounts']:
        if not isinstance(item,dict) or set(item)-{'source','target','read_only'}: raise ValueError('无效挂载定义')
        source=item.get('source','');target=item.get('target','');readonly=item.get('read_only',False)
        if not isinstance(source,str) or not isinstance(target,str) or not isinstance(readonly,bool): raise ValueError('无效挂载字段')
        if not Path(source).is_absolute(): raise ValueError('挂载源须为服务器绝对路径')
        source=str(Path(source).resolve(strict=True))
        if not Path(source).is_dir(): raise ValueError('仅允许目录挂载')
        if ',' in source+target or '\n' in source+target: raise ValueError('挂载路径不能含逗号或换行')
        normalized=PurePosixPath(target)
        if not normalized.is_absolute() or '..' in normalized.parts: raise ValueError('容器挂载路径须为绝对路径')
        target=str(normalized)
        if target=='/' or any(target==p or target.startswith(p+'/') for p in ['/workspace','/mlops-run','/proc','/sys','/dev']):
            raise ValueError('不能覆盖平台工作目录或容器系统目录')
        if source=='/' or source.startswith(('/proc','/sys','/dev','/var/run','/run')):
            raise ValueError('不能挂载宿主机系统目录')
        if any(target==m['target'] or target.startswith(m['target']+'/') or m['target'].startswith(target+'/') for m in mounts):
            raise ValueError('挂载目标不能重复或相互嵌套')
        mounts.append({'source':source,'target':target,'read_only':readonly})
    result['mounts']=mounts
    return result,info['Id']

def create_command(desc, image_id, job, run_id):
    repo=Path(desc['repository']).resolve()
    entry=(repo/desc['entrypoint']).resolve().relative_to(repo).as_posix()
    executable='bash' if entry.endswith('.sh') else 'python' if entry.endswith('.py') else '/workspace/'+entry
    command=['docker','create','--name','mlops-job-'+run_id,'--label','mlops.owner=task-runner',
             '--label','mlops.repository='+hashlib.sha256(str(repo).encode()).hexdigest(),
             '--label','mlops.run_id='+run_id,'--init','--user',f'{os.getuid()}:{os.getgid()}',
             '--workdir','/workspace','--network',desc['network'],'--shm-size',desc['shm_size'],
             '--env','HOME=/tmp','--env','PYTHONUNBUFFERED=1',
             '--env','MLOPS_RUN_ID='+run_id,'--env','MLOPS_CONFIG_FILE=/mlops-run/config.json',
             '--env','MLOPS_RESULT_FILE=/mlops-run/result.json',
             '--mount',f'type=bind,src={repo},dst=/workspace',
             '--mount',f'type=bind,src={job.resolve()},dst=/mlops-run',
             '--entrypoint',executable]
    if desc['gpus']:
        command+=['--gpus','all' if desc['gpus']=='all' else '"device='+desc['gpus']+'"']
    for mount in desc['mounts']:
        command+=['--mount',f'type=bind,src={mount["source"]},dst={mount["target"]}'+(',readonly' if mount['read_only'] else '')]
    command.append(image_id)
    if entry.endswith(('.sh','.py')): command.append('/workspace/'+entry)
    command.append('/mlops-run/config.json')
    return command

def execute(desc, image_id, job, run_id, status, persist):
    # Never pull implicitly, and never resolve a mutable tag after submission.
    docker('image','inspect',image_id)
    repo_key=hashlib.sha256(str(Path(desc['repository']).resolve()).encode()).hexdigest()
    if docker('ps','--quiet','--filter','label=mlops.repository='+repo_key):
        raise ValueError('该仓库仍有运行中的任务容器，请先核验现有任务')
    command=create_command(desc,image_id,job,run_id)
    from generic import save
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
