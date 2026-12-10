'use strict';
// Presentation-only localization. Never translate config values, IDs or raw logs.
(() => {
const entries = [
['运行参数','実行パラメータを表示','View run parameters'],
['本次运行保存的参数快照','この実行で保存されたパラメータ','Parameter snapshot saved for this run'],
['正在读取运行参数…','実行パラメータを読み込み中…','Loading run parameters…'],
['该记录未保存运行参数。','この記録には実行パラメータが保存されていません。','No parameters were saved for this run.'],
['读取运行参数失败：','実行パラメータの読み込みに失敗：','Failed to load run parameters: '],
['界面语言','表示言語','Language'],['界面主题','テーマ','Theme'],
['普通主题','標準','Standard'],['暗黑主题','ダーク','Dark'],['和风主题','和風','Japanese'],['中华主题','中華','Chinese'],
['工作空间','ワークスペース','Workspace'],['ARDIC 工作空间','ARDIC ワークスペース','ARDIC workspace'],['内网开发环境','社内開発環境','Internal development'],
['流水线工作台','パイプライン','Pipeline studio'],['运行记录','実行履歴','Run history'],['模块入口','モジュール','Modules'],
['让每一次训练，都有迹可循','すべての学習を、追跡可能に','Make every training run traceable'],['让每一次训练，都有迹可循。','すべての学習を、追跡可能に。','Make every training run traceable.'],['每一次运行，都有据可查。','すべての実行を、記録に残す。','Every run, fully documented.'],
['从数据准备到模型训练，在一个工作台中配置、运行与追踪。','データ準備からモデル学習まで、一つの画面で設定・実行・追跡。','Configure, run and track everything from data preparation to model training.'],
['查看真实任务状态、执行日志与冻结的运行配置。','実際のタスク状態、実行ログ、確定した設定を確認できます。','Inspect live task status, logs and frozen run configurations.'],
['刷新状态','状態を更新','Refresh'],['已注册模块','登録モジュール','Registered modules'],['独立入口，按需运行','独立した入口から必要に応じて実行','Independent entry points'],['正在运行','実行中','Running'],['平台 Runner 任务','プラットフォームの Runner タスク','Platform runner tasks'],['成功运行','成功した実行','Successful runs'],['最近 100 条运行记录','直近100件の実行履歴','Last 100 runs'],['最近运行','直近の実行','Latest run'],['等待读取运行状态','実行状態を読み込み中','Loading run status'],
['选择模块','モジュールを選択','Choose a module'],['每个模块对应独立的执行环境','モジュールごとに独立した実行環境','Each module has its own execution environment'],['Labelme 数据转换','Labelme データ変換','Labelme conversion'],['Labelme 标注转 YOLO 检测数据集','Labelme 注釈を YOLO 検出データセットに変換','Convert Labelme annotations to YOLO datasets'],['YOLO 训练','YOLO 学習','YOLO training'],['单卡缺陷检测训练','単一GPUで欠陥検出モデルを学習','Single-GPU defect detection training'],['MS-SWIFT 训练','MS-SWIFT 学習','MS-SWIFT training'],['单卡语言模型微调','単一GPUで言語モデルを微調整','Single-GPU language model fine-tuning'],['独立环境','独立環境','Isolated environment'],
['配置运行参数','実行パラメータ','Configure parameters'],['表单','フォーム','Form'],['参数由模块 Schema 提供','パラメータはモジュールの Schema に基づきます','Parameters come from the module schema'],['参数读取自当前平台配置与模块 Schema','現在の設定とモジュール Schema を使用','Using current platform configuration and module schema'],['模板来自 SWIFT 仓库，覆盖项由其 Schema 定义','SWIFT リポジトリのテンプレートと Schema を使用','Templates and override schema come from the SWIFT repository'],['恢复默认配置','既定の設定に戻す','Restore defaults'],['完整运行配置','実行設定全体','Full run configuration'],['修改仅用于本次提交，不覆盖配置文件','変更は今回の実行のみ。設定ファイルは上書きしません','Changes apply to this submission only; config files stay unchanged'],['导出 JSON','JSON を保存','Export JSON'],
['运行预览','実行プレビュー','Run preview'],['检查配置，然后开始','設定を確認して実行','Review configuration and start'],['执行模块','実行モジュール','Module'],['运行环境','実行環境','Environment'],['参数来源','設定の取得元','Configuration source'],['平台配置 / 模块 Schema','設定 / モジュール Schema','Config / Module schema'],['任务追踪','実行の追跡','Tracking'],['配置将经过服务端校验，交由已有 Runner 执行。相同环境同时只运行一个任务。','サーバーで設定を検証し、既存の Runner で実行します。同じ環境では同時に1タスクのみ実行できます。','The server validates your configuration and dispatches it to the existing runner. One task per environment at a time.'],['尚未校验本次配置','設定は未検証です','Configuration has not been validated'],['校验配置','設定を検証','Validate configuration'],['运行此模块','モジュールを実行','Run module'],['提交后可离开页面，任务在服务器持续执行。','送信後は画面を閉じても、サーバーで処理が続きます。','After submission, tasks continue on the server even if you leave this page.'],
['数据处理、视觉训练与语言模型微调保持独立。这里负责连接它们。','データ処理、画像モデル学習、言語モデル微調整を独立させ、この画面でつなぎます。','Data processing, vision training and language model fine-tuning stay independent. This workspace connects them.'],['筛选运行状态','実行状態で絞り込む','Filter run status'],['全部状态','すべての状態','All states'],['运行中','実行中','Running'],['启动中','起動中','Starting'],['已完成','完了','Succeeded'],['失败 / 中断','失敗 / 中断','Failed / interrupted'],['失败','失敗','Failed'],['已中断','中断','Interrupted'],['每 5 秒刷新','5秒ごとに更新','Refreshes every 5 seconds'],['运行 ID','実行 ID','Run ID'],['模块 / 环境','モジュール / 環境','Module / Environment'],['状态','状態','Status'],['开始时间','開始日時','Started'],['查看日志','ログを表示','View logs'],['还没有符合条件的运行记录','条件に一致する実行はありません','No runs match this filter'],['从配置到结果，保持可追溯。','設定から結果まで、追跡可能に。','Traceable from configuration to results.'],
['确认运行','実行の確認','Confirm run'],['关闭','閉じる','Close'],['将使用以下已校验参数，在服务器启动真实任务。','検証済みの以下の設定で、サーバー上の実際のタスクを開始します。','This will start a real server task using the validated parameters below.'],['返回修改','編集に戻る','Back to edit'],['确认提交','送信を確定','Confirm submission'],['运行详情','実行の詳細','Run details'],['实时日志','実行ログ','Live logs'],['最近 64 KB · 每 5 秒刷新','直近64 KB・5秒ごとに更新','Last 64 KB · Refreshes every 5 seconds'],['本次运行配置','今回の実行設定','Run configuration'],
['正在连接','接続中','Connecting'],['已连接内网平台','社内基盤に接続済み','Connected to platform'],['连接中断','接続が切れました','Disconnected'],['连接失败','接続失敗','Connection failed'],['暂无运行','実行履歴なし','No runs yet'],['启动第一个模块任务','最初のタスクを開始','Start your first module task'],['未知','不明','Unknown'],['正在读取日志…','ログを読み込み中…','Loading logs…'],['任务已提交，等待执行日志…','送信済み。実行ログを待っています…','Task submitted; waiting for logs…'],['任务已提交到服务器','タスクをサーバーに送信しました','Task submitted to server'],['服务端校验通过，配置可以提交','サーバー検証に成功。送信できます','Server validation passed; ready to submit'],['配置校验通过','設定の検証に成功しました','Configuration validated'],['已恢复服务器当前配置','サーバーの現在の設定に戻しました','Restored current server configuration'],['配置已修改，请重新校验','設定が変更されました。再検証してください','Configuration changed; validate again'],['JSON 中的 module 必须与所选模块一致','JSON の module は選択したモジュールと一致する必要があります','The JSON module must match the selected module'],['请输入有效数字','有効な数値を入力してください','Enter a valid number'],['请输入有效 JSON','有効な JSON を入力してください','Enter valid JSON'],
['任务参数','タスクのパラメータ','Task parameters'],['运行设置','実行設定','Runtime settings'],['模板参数覆盖 · 留空沿用模板','テンプレートの上書き・空欄は元の値を使用','Template overrides · Leave blank to inherit'],['沿用默认值','既定値を使用','Use default'],['必填','必須','Required'],['启用','有効','Enabled'],['关闭','無効','Off'],['MLflow 已启用','MLflow 有効','MLflow enabled'],['MLflow 已关闭','MLflow 無効','MLflow disabled'],['模块默认设置','モジュールの既定値','Module defaults'],
['模型权重或 YAML 结构','モデル重み / YAML 構成','Model weights or YAML'],['数据集 data.yaml','データセット data.yaml','Dataset data.yaml'],['训练输出父目录','学習出力の親ディレクトリ','Training output parent directory'],['本次训练名称','今回の学習名','Run name'],['训练轮数','エポック数','Epochs'],['输入图像尺寸','入力画像サイズ','Image size'],['批大小','バッチサイズ','Batch size'],['容器内 GPU 编号','コンテナ内 GPU 番号','GPU index inside container'],['数据加载进程数','データ読み込みワーカー数','Data loader workers'],['随机种子','乱数シード','Random seed'],['确定性训练','決定論的な学習','Deterministic training'],['早停等待轮数','早期停止の待機エポック数','Early stopping patience'],['优化器','オプティマイザー','Optimizer'],['初始学习率','初期学習率','Initial learning rate'],['禁止覆盖已有输出','既存出力の上書き禁止','Prevent overwriting outputs'],['缓存数据到内存','データをメモリにキャッシュ','Cache data in memory'],['混合精度','混合精度','Mixed precision'],['使用预训练权重','事前学習済み重みを使用','Use pretrained weights'],['启用平台 MLflow','プラットフォームの MLflow を有効化','Enable platform MLflow'],
['Labelme 原始图片及标注目录','Labelme 画像と注釈のディレクトリ','Labelme images and annotations directory'],['新数据版本输出目录','新しいデータ版の出力先','New dataset output directory'],['类别名称 JSON 文件','クラス名の JSON ファイル','Class names JSON file'],['划分随机种子','分割の乱数シード','Dataset split seed'],['训练/验证/测试比例','学習 / 検証 / テストの比率','Train / validation / test ratios'],
['SWIFT 模板名称','SWIFT テンプレート名','SWIFT preset'],['本地模型路径或模型 ID','ローカルモデルパス / モデル ID','Local model path or model ID'],['模型架构类型','モデルのアーキテクチャ','Model architecture'],['对话模板','会話テンプレート','Chat template'],['训练数据集','学習データセット','Training dataset'],['验证数据集','検証データセット','Validation dataset'],['本次训练输出目录','今回の学習出力先','Run output directory'],['微调方式','微調整方法','Fine-tuning method'],['LoRA 目标模块','LoRA 対象モジュール','LoRA target modules'],['LoRA rank','LoRA ランク','LoRA rank'],['LoRA alpha','LoRA アルファ','LoRA alpha'],['计算精度','計算精度','Compute precision'],['注意力实现','Attention の実装','Attention implementation'],['最大序列长度','最大系列長','Maximum sequence length'],['最大训练步数','最大学習ステップ数','Maximum training steps'],['单卡训练批大小','GPU ごとの学習バッチサイズ','Training batch size per GPU'],['单卡验证批大小','GPU ごとの検証バッチサイズ','Evaluation batch size per GPU'],['梯度累积步数','勾配累積ステップ数','Gradient accumulation steps'],['学习率','学習率','Learning rate'],['梯度检查点','勾配チェックポイント','Gradient checkpointing'],['保存间隔','保存間隔','Save interval'],['评估间隔','評価間隔','Evaluation interval'],['指标记录间隔','指標記録間隔','Logging interval'],['最多保存检查点','保存するチェックポイント数','Maximum saved checkpoints'],['数据处理进程数','データ処理ワーカー数','Data processing workers'],['显式指定唯一输出目录','一意の出力先を明示指定','Explicit unique output directory'],['使用 Hugging Face','Hugging Face を使用','Use Hugging Face'],['量化方法','量子化方式','Quantization method'],['量化位数','量子化ビット数','Quantization bits'],['额外指标报告器','追加の指標レポーター','Additional metric reporters'],['实验显示名称','実験の表示名','Experiment display name'],['启用 BF16','BF16 を有効化','Enable BF16'],['启用 FP16','FP16 を有効化','Enable FP16'],['CPU 训练','CPU で学習','CPU training'],['分布式通信后端','分散通信バックエンド','Distributed backend'],['DeepSpeed 配置','DeepSpeed 設定','DeepSpeed configuration'],['恢复检查点路径','再開するチェックポイントのパス','Resume checkpoint path'],
['状态刷新失败：','状態の更新に失敗：','Status refresh failed: '],['。请检查 SSH 隧道；当前页面保留上次数据。','。SSH トンネルを確認してください。前回のデータを表示しています。','. Check the SSH tunnel; the last available data is shown.'],['平台初始化失败：','初期化に失敗：','Platform initialization failed: '],['。恢复连接后请刷新页面。','。接続復旧後、ページを再読み込みしてください。','. Reload the page after reconnecting.']
];
entries.push(
['创建模块','モジュールを作成','Create module'],['编辑所选模块','選択したモジュールを編集','Edit selected module'],
['自定义模块','カスタムモジュール','Custom module'],['模块名称','モジュール名','Module name'],['说明','説明','Description'],
['服务器代码仓目录','サーバー上のリポジトリ','Server repository directory'],['发现仓库配置','設定を検出','Discover configuration'],
['启动脚本（仓库相对路径）','起動スクリプト（相対パス）','Startup script (relative path)'],
['参数文件（仓库相对路径）','設定ファイル（相対パス）','Parameter file (relative path)'],
['JSON Schema（可选，相对路径）','JSON Schema（任意、相対パス）','JSON Schema (optional, relative path)'],
['保存模块','モジュールを保存','Save module'],['移除模块','モジュールを削除','Remove module'],['执行结果','実行結果','Results'],
['由项目参数和启动脚本管理','プロジェクト側で管理','Managed by the project'],
['项目仓库中的参数文件','リポジトリ内の設定ファイル','Configuration in the project repository'],
['模块由使用者创建与保存','ユーザーが作成・保存したモジュール','Modules created and saved by users'],
['尚未保存模块。点击“创建模块”，连接你自己的代码仓。','モジュールがありません。「モジュールを作成」からリポジトリを登録してください。','No saved modules. Choose Create module to connect your repository.']
);
entries.push(['运行镜像','実行イメージ','Container image'],['刷新镜像列表','イメージ一覧を更新','Refresh images'],['请选择服务器已加载的镜像','ロード済みイメージを選択','Select a locally installed image'],['GPU 编号（留空为 CPU）','GPU ID（空欄は CPU）','GPU IDs (empty for CPU)'],['共享内存','共有メモリ','Shared memory'],['容器网络','コンテナネットワーク','Container network'],['额外数据挂载（JSON 数组）','追加マウント（JSON 配列）','Additional mounts (JSON array)']);
const translations = new Map(entries.map(([zh,ja,en])=>[zh,{ja,en}]));
translations.set('。',{ja:'。',en:'.'});
for(const [zh,ja,en] of [
['已停止','停止済み','Stopped'],['重启','再実行','Restart'],['停止','停止','Stop'],['删除','削除','Delete'],['操作','操作','Actions'],
['已提交重启任务','再実行を送信しました','Restart submitted'],['任务已停止','タスクを停止しました','Task stopped'],['运行记录已删除','実行履歴を削除しました','Run record deleted'],
['按原参数新建一次运行？已有输出目录仍受项目保护，不会自动清空。','同じ設定で再実行しますか？既存の出力は自動削除されません。','Start a new run with the same parameters? Existing output will not be cleared.'],
['停止此任务？未保存的训练进度可能丢失。','このタスクを停止しますか？未保存の進捗は失われる場合があります。','Stop this task? Unsaved training progress may be lost.'],
['删除此运行记录？日志和训练输出文件会保留。','この実行履歴を削除しますか？ログと出力ファイルは保持されます。','Delete this run record? Logs and output files will be retained.'],
['重启任务','タスクを再実行','Restart task'],
['基于本次历史参数快照，可直接修改后重启；已有输出目录不会自动清空。','この実行のパラメータを編集して再実行できます。既存の出力先は自動削除されません。','Edit the saved parameter snapshot before restarting. Existing output directories will not be cleared.'],
['容器环境','コンテナ設定','Container runtime'],
['恢复原快照','元の設定に戻す','Restore snapshot'],
['载入到工作台','ワークスペースに読み込む','Load into studio'],
['运行参数（JSON）','実行パラメータ（JSON）','Run parameters (JSON)'],
['容器运行设置（JSON，留空沿用原快照容器设置）','コンテナ設定（JSON・空欄で元の設定を使用）','Container runtime (JSON; leave empty to keep snapshot runtime)'],
['取消','キャンセル','Cancel'],
['确认重启','再実行を確定','Confirm restart'],
['可直接提交，或修改参数后校验并重启','そのまま送信するか、パラメータを編集して検証・再実行できます','Submit directly, or edit parameters and validate before restarting'],
['配置已修改，可直接提交或先校验配置','設定を変更しました。送信または検証できます','Configuration modified; validate or submit directly'],
['服务端校验通过，可以重启','サーバー検証に成功。再実行できます','Server validation passed; ready to restart'],
['已恢复该次运行原快照参数','元の実行パラメータに戻しました','Restored original snapshot parameters'],
['已载入历史参数到工作台','履歴パラメータをワークスペースに読み込みました','Loaded historical parameters into studio'],
['该记录没有可用的参数快照，无法重启','この記録には再実行可能なパラメータがありません','No parameter snapshot is available to restart this run'],
['GPU 状态监控','GPU モニター','GPU monitor'],
['显存占用','VRAM 使用量','VRAM usage'],
['每 2 秒刷新','2秒ごとに更新','Refreshes every 2s'],
['设备参数','デバイスパラメータ','Device parameters'],
['实时同步 nvidia-smi','nvidia-smi リアルタイム同期','Live nvidia-smi telemetry'],
['核心利用率','GPU 使用率','GPU utilization'],
['功耗 / 上限','消費電力 / 上限','Power draw / limit'],
['显存已用 / 总量','VRAM 使用 / 合計','VRAM used / total'],
['显存带宽利用率','メモリ帯域使用率','Memory bus utilization'],
['温度（核心 / 显存）','温度（GPU / メモリ）','Temperature (GPU / Mem)'],
['核心 / SM / 显存频率','GPU / SM / メモリ周波数','Graphics / SM / Mem clocks'],
['计算 / 持久 / MIG','計算 / 永続 / MIG','Compute / Persist / MIG'],
['PCIe 总线 / 链路','PCIe バス / リンク','PCIe bus / link'],
['PCIe 吞吐（TX / RX）','PCIe 転送（TX / RX）','PCIe throughput (TX / RX)'],
['风扇 / ECC 未纠错','ファン / ECC エラー','Fan / Uncorrected ECC'],
['活跃进程','実行中プロセス','Active processes'],
['GPU 计算进程','GPU プロセス','GPU processes'],
['类型','種別','Type'],
['进程名','プロセス名','Process name'],
['当前无活跃 GPU 进程','実行中の GPU プロセスはありません','No running GPU processes'],
['原始 nvidia-smi 输出','生の nvidia-smi 出力','Raw nvidia-smi output'],
['未检测到可用 NVIDIA GPU','利用可能な NVIDIA GPU が見つかりません','No NVIDIA GPUs detected']
]) translations.set(zh,{'ja':ja,'en':en});
// Close actions and boolean choices share a Chinese label; use context below.
const languages=['zh-CN','ja','en'], themes=['normal','dark','japanese','chinese'];
const stored=(key,fallback,allowed)=>{try { const value=localStorage.getItem(key);return allowed.includes(value)?value:fallback; }catch{return fallback;}};
let locale=stored('zjan.mlops.language','zh-CN',languages);
let theme=stored('zjan.mlops.theme','normal',themes);
const remember=(key,value)=>{try{localStorage.setItem(key,value);}catch{}};
const records=new WeakMap();
function translate(text){
  if(locale==='zh-CN')return text;
  const exact=translations.get(text.trim());
  if(exact)return text.replace(text.trim(),exact[locale]);
  // UI decorations and dynamic error prefixes are independent of domain values.
  return [...translations].sort((a,b)=>b[0].length-a[0].length).reduce((out,[key,value])=>out.split(key).join(value[locale]),text);
}
function update(target,key,read,write){
  const map=records.get(target)||{}; const current=read();
  let saved=map[key];if(!saved||saved.rendered!==current)saved={source:current};
  let rendered=translate(saved.source);
  if(saved.source==='关闭'&&(target.nodeType===Node.TEXT_NODE?target.parentElement:target).tagName!=='OPTION')rendered=locale==='ja'?'閉じる':locale==='en'?'Close':'关闭';
  if(rendered!==current)write(rendered);
  map[key]={source:saved.source,rendered};records.set(target,map);
}
function apply(){
  observer.disconnect();
  document.documentElement.lang=locale;document.documentElement.dataset.theme=theme;
  const walk=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
  while(walk.nextNode()){
    const node=walk.currentNode;
    if(!node.parentElement?.closest('script,style,pre,code,textarea,#language-select,[translate=no]')&&node.textContent.trim())update(node,'text',()=>node.textContent,v=>node.textContent=v);
  }
  document.querySelectorAll('[aria-label],[placeholder],[title]').forEach(el=>{
    if(el.closest('pre,code,textarea'))return;
    ['aria-label','placeholder','title'].forEach(attr=>{if(el.hasAttribute(attr))update(el,attr,()=>el.getAttribute(attr),v=>el.setAttribute(attr,v));});
  });
  observer.observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['aria-label','placeholder','title']});
}
let scheduled=false;
const observer=new MutationObserver(()=>{if(!scheduled){scheduled=true;queueMicrotask(()=>{scheduled=false;apply();});}});
window.MLOpsI18n={get locale(){return locale;},translate};
const languageSelect=document.getElementById('language-select'), themeSelect=document.getElementById('theme-select');
languageSelect.value=locale;themeSelect.value=theme;
languageSelect.addEventListener('change',()=>{locale=languageSelect.value;remember('zjan.mlops.language',locale);apply();window.dispatchEvent(new Event('mlops:language'));});
themeSelect.addEventListener('change',()=>{theme=themeSelect.value;remember('zjan.mlops.theme',theme);apply();});
apply();
})();
