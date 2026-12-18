import json, os, tempfile
from pathlib import Path
FILE=Path.home()/'.config/gamin-thermal/ui.json'
LANGS={'en':'English','es':'Español','pt':'Português','zh':'简体中文','ja':'日本語'}
TRANSLATION_ORDER=('es','en','pt','zh','ja')
try: lang=json.loads(FILE.read_text()).get('language','en')
except (OSError,ValueError,AttributeError): lang='en'
if lang not in LANGS: lang='en'
# UI vocabulary; raw diagnostics and kernel output remain unaltered.
ROWS='''CONTROL TÉRMICO AMD|AMD THERMAL CONTROL|CONTROLE TÉRMICO AMD|AMD 温度控制|AMD 温度制御
Consultando servicio...|Checking service...|Consultando serviço...|正在检查服务…|サービス確認中…
PROTECCIÓN ACTIVA|PROTECTION ACTIVE|PROTEÇÃO ATIVA|保护已启用|保護有効
SERVICIO NO ACTIVO|SERVICE INACTIVE|SERVIÇO INATIVO|服务未运行|サービス停止中
SERVICIO ACTIVO · límite sin verificar|SERVICE ACTIVE · limit not verified|SERVIÇO ATIVO · limite não verificado|服务运行 · 限值未验证|サービス稼働 · 上限未確認
LÍMITE NO CONFIRMADO|LIMIT NOT CONFIRMED|LIMITE NÃO CONFIRMADO|限值未确认|上限未確認
Información avanzada|Advanced information|Informações avançadas|高级信息|詳細情報
Ocultar información avanzada|Hide advanced information|Ocultar informações avançadas|隐藏高级信息|詳細情報を隠す
Control manual del CPU|Manual CPU control|Controle manual da CPU|CPU 手动控制|CPU 手動制御
Núcleos físicos|Physical cores|Núcleos físicos|物理核心|物理コア
Hilos lógicos|Logical threads|Threads lógicas|逻辑线程|論理スレッド
Frecuencia media/máx.|Average/max frequency|Frequência média/máx.|平均/最高频率|平均/最大周波数
Uso CPU|CPU usage|Uso da CPU|CPU 使用率|CPU 使用率
Controlador|Driver|Driver|驱动|ドライバー
Gobernador|Governor|Governador|调频策略|ガバナー
Tope|Cap|Limite|上限|上限
Sensor GPU|GPU sensor|Sensor da GPU|GPU 传感器|GPU センサー
Integrada|Integrated|Integrada|集成显卡|内蔵 GPU
Usada / total|Used / total|Usada / total|已用 / 总量|使用量 / 合計
Disponible|Available|Disponível|可用|利用可能
Consumo|Power|Consumo|功耗|消費電力
Uso|Usage|Uso|使用率|使用率
Alerta NVIDIA (°C)|NVIDIA alert (°C)|Alerta NVIDIA (°C)|NVIDIA 警报 (°C)|NVIDIA 警告 (°C)
Guardar alerta|Save alert|Salvar alerta|保存警报|警告を保存
Diagnóstico|Diagnostics|Diagnóstico|诊断|診断
Límite configurado|Configured limit|Limite configurado|设定上限|設定上限
Límite efectivo|Effective limit|Limite efetivo|实际限值|実効上限
Último límite leído del firmware|Last firmware limit read|Último limite lido do firmware|最近读取的固件限值|最後に読み取ったファームウェア上限
Inicio automático|Autostart|Início automático|自动启动|自動起動
HISTORIAL CPU (verde) / NVIDIA (azul) · aprox. 4 min|CPU (green) / NVIDIA (blue) history · ~4 min|Histórico CPU (verde) / NVIDIA (azul) · ~4 min|CPU（绿）/ NVIDIA（蓝）历史 · 约4分钟|CPU（緑）/ NVIDIA（青）履歴 · 約4分
LÍMITE TÉRMICO|THERMAL LIMIT|LIMITE TÉRMICO|温度上限|温度上限
Aplicar y guardar límite|Apply and save limit|Aplicar e salvar limite|应用并保存上限|上限を適用・保存
Restaurar valor predeterminado (95 °C)|Restore default (95 °C)|Restaurar padrão (95 °C)|恢复默认值 (95 °C)|既定値に戻す (95 °C)
Activar protección e inicio automático|Enable protection and autostart|Ativar proteção e início automático|启用保护和自动启动|保護と自動起動を有効化
Detener vigilancia (conservar límite)|Stop monitoring (keep limit)|Parar monitoramento (manter limite)|停止监控（保留上限）|監視を停止（上限維持）
NVIDIA · protección de emergencia manual|NVIDIA · manual emergency protection|NVIDIA · proteção de emergência manual|NVIDIA · 手动紧急保护|NVIDIA · 手動緊急保護
Límite actual|Current limit|Limite atual|当前上限|現在の上限
Límite NVIDIA|NVIDIA limit|Limite NVIDIA|NVIDIA 上限|NVIDIA 上限
Reducir potencia (emergencia)|Reduce power (emergency)|Reduzir potência (emergência)|降低功耗（紧急）|電力を下げる（緊急）
Restaurar potencia anterior|Restore previous power|Restaurar potência anterior|恢复原功耗|以前の電力に戻す
MODO DESATENDIDO|UNATTENDED MODE|MODO AUTÔNOMO|无人值守模式|無人運転モード
Consultando guardia...|Checking guard...|Consultando proteção...|正在检查守护服务…|監視サービス確認中…
Opciones de emergencia|Emergency options|Opções de emergência|紧急选项|緊急オプション
Guardia activa|Guard active|Proteção ativa|守护服务运行|監視サービス有効
Guardia sin confirmar / sensor no disponible|Guard unverified / sensor unavailable|Proteção não confirmada / sensor indisponível|守护未确认 / 传感器不可用|監視未確認 / センサー利用不可
Acción crítica|Critical action|Ação crítica|紧急操作|緊急動作
PROTECCIÓN DESATENDIDA|UNATTENDED PROTECTION|PROTEÇÃO AUTÔNOMA|无人值守保护|無人運転保護
Reducir potencia NVIDIA automáticamente (si compatible)|Automatically reduce NVIDIA power (if supported)|Reduzir potência NVIDIA automaticamente (se compatível)|自动降低 NVIDIA 功耗（若支持）|NVIDIA 電力を自動低減（対応時）
Permitir acción crítica automática (suspender o apagar)|Allow automatic critical action (suspend or shut down)|Permitir ação crítica automática (suspender ou desligar)|允许自动紧急操作（睡眠或关机）|自動緊急動作を許可（サスペンドまたは終了）
Suspender|Suspend|Suspender|睡眠|サスペンド
Apagar|Shut down|Desligar|关机|シャットダウン
Reducir GPU a partir de (°C)|Reduce GPU power at (°C)|Reduzir GPU a partir de (°C)|GPU 降功耗阈值 (°C)|GPU 電力低減温度 (°C)
Acción crítica por CPU (°C)|CPU critical action (°C)|Ação crítica da CPU (°C)|CPU 紧急阈值 (°C)|CPU 緊急温度 (°C)
Acción crítica por NVIDIA (°C)|NVIDIA critical action (°C)|Ação crítica NVIDIA (°C)|NVIDIA 紧急阈值 (°C)|NVIDIA 緊急温度 (°C)
Tiempo crítico sostenido (s)|Critical duration (s)|Duração crítica (s)|持续临界时间 (秒)|緊急温度継続時間 (秒)
Aplicar y guardar opciones|Apply and save options|Aplicar e salvar opções|应用并保存选项|設定を適用・保存
Cancelar|Cancel|Cancelar|取消|キャンセル
Abrir programa|Open application|Abrir programa|打开程序|アプリを開く
Salir del programa|Quit application|Sair do programa|退出程序|アプリを終了
Minimizar a la bandeja|Minimize to tray|Minimizar para a bandeja|最小化到托盘|トレイに最小化
Cerrar ventana: CPU y guardia desatendida siguen activos según configuración.|Closing the dashboard leaves configured CPU and unattended protection active.|Fechar o painel mantém a proteção configurada ativa.|关闭面板后，已配置的保护仍在运行。|パネルを閉じても設定済みの保護は継続します。
CONTROL MANUAL DEL PROCESADOR|MANUAL CPU CONTROL|CONTROLE MANUAL DO PROCESSADOR|处理器手动控制|CPU 手動制御
Frecuencia mínima (MHz)|Minimum frequency (MHz)|Frequência mínima (MHz)|最低频率 (MHz)|最低周波数 (MHz)
Frecuencia máxima (MHz)|Maximum frequency (MHz)|Frequência máxima (MHz)|最高频率 (MHz)|最高周波数 (MHz)
Ámbito (CPU lógicas según política)|Scope (logical CPUs by policy)|Escopo (CPUs lógicas por política)|范围（按策略的逻辑 CPU）|範囲（ポリシー別論理 CPU）
Turbo global|Global boost|Turbo global|全局加速|全体ブースト
Reaplicar perfil al iniciar Linux (opcional)|Reapply profile at Linux startup (optional)|Reaplicar perfil ao iniciar Linux (opcional)|开机重新应用配置（可选）|起動時に設定を再適用（任意）
Aplicar y guardar perfil|Apply and save profile|Aplicar e salvar perfil|应用并保存配置|プロファイルを適用・保存
Restaurar configuración anterior|Restore previous settings|Restaurar configuração anterior|恢复之前的设置|以前の設定に戻す
Cerrar sin cambiar nada|Close without changes|Fechar sem alterações|关闭且不更改|変更せず閉じる
MEMORIA DEL SISTEMA|SYSTEM MEMORY|MEMÓRIA DO SISTEMA|系统内存|システムメモリ
FRECUENCIA POR CPU LÓGICA (reportada por Linux)|LOGICAL CPU FREQUENCY (Linux reported)|FREQUÊNCIA POR CPU LÓGICA (Linux)|逻辑 CPU 频率（Linux 报告）|論理 CPU 周波数（Linux 報告）
CACHÉS (instancias únicas según sysfs)|CACHES (unique sysfs instances)|CACHES (instâncias únicas sysfs)|缓存（sysfs 唯一实例）|キャッシュ（sysfs 個別インスタンス）
SISTEMA|SYSTEM|SISTEMA|系统|システム
Fabricante|Vendor|Fabricante|厂商|ベンダー
Arquitectura|Architecture|Arquitetura|架构|アーキテクチャ
Familia|Family|Família|系列|ファミリー
Modelo|Model|Modelo|型号|モデル
Distribución|Distribution|Distribuição|发行版|ディストリビューション
Equipo|Host|Máquina|主机|ホスト
Usada|Used|Usada|已用|使用量
VRAM usada|Used VRAM|VRAM usada|已用显存|VRAM 使用量
VRAM total|Total VRAM|VRAM total|总显存|VRAM 合計
Límite mínimo|Minimum limit|Limite mínimo|最低限值|最小上限
Límite máximo|Maximum limit|Limite máximo|最高限值|最大上限
Reloj gráfico|Graphics clock|Clock gráfico|图形时钟|GPU クロック
Reloj memoria|Memory clock|Clock memória|显存时钟|メモリクロック
Datos no disponibles|Data unavailable|Dados indisponíveis|数据不可用|データ利用不可
N/D|N/A|N/D|不可用|不明
Sin intervenciones|No interventions|Sem intervenções|无干预|介入なし'''
ROWS += '\n' + "Desactivar protección|Disable protection|Desativar proteção|禁用保护|保護を無効化\nSe detendrá el servicio y su inicio automático. Se conservará el límite guardado, pero el firmware podría cambiarlo sin vigilancia. ¿Continuar?|The service and autostart will stop. The saved limit remains, but firmware could change it without monitoring. Continue?|O serviço e a inicialização automática serão interrompidos. O limite salvo permanece, mas o firmware pode alterá-lo sem monitoramento. Continuar?|服务和自动启动将停止。已保存的限值保留，但固件可能在无人监控时更改它。继续？|サービスと自動起動を停止します。保存上限は維持されますが、監視なしではファームウェアが変更する場合があります。続行しますか？\nEmergencia NVIDIA|NVIDIA emergency|Emergência NVIDIA|NVIDIA 紧急保护|NVIDIA 緊急保護\nReducir el límite actual de potencia aproximadamente un 25 %, dentro del rango permitido por NVIDIA. No se cancelarán procesos, pero pueden ir más despacio. ¿Aplicar ahora?|Reduce the current power limit by about 25%, within NVIDIA's allowed range. Processes will not be cancelled, but may slow down. Apply now?|Reduzir o limite de potência atual em cerca de 25%, dentro da faixa permitida pela NVIDIA. Os processos não serão cancelados, mas podem ficar mais lentos. Aplicar agora?|在 NVIDIA 允许的范围内将当前功耗上限降低约 25%。进程不会被取消，但可能变慢。现在应用？|NVIDIA の許容範囲内で現在の電力上限を約25%低減します。処理は中止しませんが、遅くなる場合があります。今すぐ適用しますか？\nSuspender puede invalidar tareas CUDA; apagar puede perder datos sin guardar. Sin autorización no se ejecutará ninguna de las dos acciones.|Suspend may invalidate CUDA jobs; shutdown may lose unsaved data. Neither action runs without authorization.|Suspender pode invalidar tarefas CUDA; desligar pode perder dados não salvos. Nenhuma ação será executada sem autorização.|睡眠可能使 CUDA 任务失效；关机可能丢失未保存的数据。未经授权不会执行。|サスペンドでCUDA処理が失敗し、終了で未保存データを失う場合があります。許可なしでは実行しません。\nGPU: reducción aproximada del 25 % tras 10 s; recuperación 7 °C por debajo del umbral durante 60 s. Desactivar conserva cualquier reducción ya aplicada; puedes restaurarla manualmente.|GPU: about 25% reduction after 10 s; restore after 60 s at 7 °C below threshold. Disabling keeps any reduction already applied; restore it manually.|GPU: redução de cerca de 25% após 10 s; recuperação após 60 s a 7 °C abaixo do limiar. Desativar mantém a redução já aplicada; restaure manualmente.|GPU：持续10秒后降低约25%；低于阈值7°C持续60秒后恢复。禁用会保留已应用的限制，可手动恢复。|GPU：10秒後に約25%低減。しきい値より7°C低い状態が60秒続くと復元。無効化しても適用済みの制限は残り、手動で復元できます。\nAutorizar acción crítica|Authorize critical action|Autorizar ação crítica|授权紧急操作|緊急動作を許可\nSe permite suspender el equipo (la tarea CUDA puede fallar).|Suspending is allowed (CUDA jobs may fail).|Suspender é permitido (tarefas CUDA podem falhar).|允许设备睡眠（CUDA 任务可能失败）。|サスペンドを許可します（CUDA 処理が失敗する場合があります）。\nSe permite apagar el equipo (puede perderse trabajo).|Shutdown is allowed (work may be lost).|Desligar é permitido (trabalho pode ser perdido).|允许关机（工作可能丢失）。|シャットダウンを許可します（作業が失われる場合があります）。\nSi la temperatura crítica persiste, actuará sin pedir confirmación. ¿Confirmar?|If critical temperature persists, the action runs without asking again. Confirm?|Se a temperatura crítica persistir, a ação será executada sem confirmação. Confirmar?|若临界温度持续，将不再询问直接执行。确认？|臨界温度が続くと再確認なしで実行します。許可しますか？\nAplicar perfil|Apply profile|Aplicar perfil|应用配置|プロファイル適用\nSe modificarán los límites de frecuencia del CPU. Esto puede cambiar el rendimiento y el consumo. ¿Continuar?|CPU frequency limits will change. This may affect performance and power use. Continue?|Os limites de frequência da CPU serão alterados. Isso pode afetar desempenho e consumo. Continuar?|将修改 CPU 频率上限和下限，可能影响性能和功耗。继续？|CPU 周波数制限を変更します。性能と消費電力に影響する場合があります。続行しますか？\nRestaurar los valores previos al primer ajuste manual y quitar el perfil de arranque?|Restore values from before the first manual adjustment and remove the boot profile?|Restaurar valores anteriores ao primeiro ajuste manual e remover o perfil de inicialização?|恢复首次手动调整前的数值并删除启动配置？|最初の手動調整前の値に戻し、起動プロファイルを削除しますか？\nGuardar opciones|Save options|Salvar opções|保存选项|設定を保存\nHay cambios sin guardar. ¿Guardarlos antes de cerrar?|There are unsaved changes. Save before quitting?|Há alterações não salvas. Salvar antes de sair?|有未保存的更改。退出前保存？|未保存の変更があります。終了前に保存しますか？\nHay un cambio administrativo en curso. Cierra la ventana cuando termine.|An administrative operation is running. Quit after it finishes.|Há uma operação administrativa em andamento. Saia quando terminar.|管理操作正在运行，请等待其结束后退出。|管理操作が実行中です。完了後に終了してください。\nTodas las políticas|All policies|Todas as políticas|所有策略|すべてのポリシー\nSin cambios|No change|Sem alteração|不更改|変更なし\nActivado|Enabled|Ativado|已启用|有効\nDesactivado|Disabled|Desativado|已禁用|無効\nNo disponible|Unavailable|Indisponível|不可用|利用不可\nLa protección térmica sigue activa. Los controles dependen del driver.|Thermal protection remains active. Controls depend on the driver.|A proteção térmica continua ativa. Os controles dependem do driver.|温度保护仍然有效，控制功能取决于驱动。|温度保護は有効のままです。制御機能はドライバーに依存します。\nRango común editable|Common editable range|Faixa editável comum|共同可编辑范围|共通編集可能範囲\nCPU lógicas|Logical CPUs|CPUs lógicas|逻辑 CPU|論理 CPU\nFrecuencias actuales|Current frequencies|Frequências atuais|当前频率|現在の周波数\nTurbo actual|Current boost|Turbo atual|当前加速|現在のブースト\nEl máximo Turbo no es un límite editable salvo que el driver lo exponga.|Maximum boost is not an editable limit unless exposed by the driver.|O turbo máximo não é editável a menos que o driver o exponha.|除非驱动提供，否则最高加速频率不可编辑。|ドライバーが公開しない限り最大ブースト周波数は編集できません。\nSin esta opción, se guardan los valores y el perfil, pero no se fuerza al reiniciar. Otros gestores de energía pueden cambiar las políticas.|Without this option, settings are saved but not enforced at boot. Other power managers may change policies.|Sem esta opção, os valores são salvos, mas não impostos ao iniciar. Outros gerenciadores de energia podem alterar as políticas.|关闭此选项仍会保存配置，但开机不强制应用。其他电源管理器可能更改策略。|この設定なしでも保存されますが起動時は適用しません。他の電源管理ツールが変更する場合があります。\nEsperando autorización administrativa...|Waiting for administrative authorization...|Aguardando autorização administrativa...|等待管理员授权…|管理者の承認を待っています…\nNo se completó la operación.|Operation did not complete.|A operação não foi concluída.|操作未完成。|操作が完了しませんでした。\nGPU: monitorización sin cambios de potencia o frecuencia.|GPU: monitoring without power or frequency changes.|GPU: monitoramento sem alterar potência ou frequência.|GPU：仅监控，不修改功耗或频率。|GPU：電力や周波数を変更せず監視。\nGPU NVIDIA: sensor no disponible o en espera.|NVIDIA GPU: sensor unavailable or waiting.|GPU NVIDIA: sensor indisponível ou aguardando.|NVIDIA GPU：传感器不可用或等待中。|NVIDIA GPU：センサー利用不可または待機中。\nALERTA NVIDIA|NVIDIA ALERT|ALERTA NVIDIA|NVIDIA 警报|NVIDIA 警告\nnormal respecto a alerta de|below alert threshold of|abaixo do limiar de|低于警报阈值|警告しきい値未満\nrecuperación guardada|recovery saved|recuperação salva|恢复值已保存|復元値を保存済み\nsin reducción registrada|no reduction recorded|sem redução registrada|无降功耗记录|低減記録なし\nno comprobado|not verified|não verificado|未验证|未確認\nesperando registro accesible|waiting for accessible log|aguardando registro acessível|等待可访问日志|アクセス可能なログ待ち\nCPU desconocido|Unknown CPU|CPU desconhecida|未知 CPU|不明な CPU\n"
ROWS += "\nMonitor|Monitor|Monitor|监控|モニター\nControles|Controls|Controles|控制|制御\n"
ROWS += "\nTemp. actual|Temp.|Temp. atual|当前温度|現在温度\n"
ROWS += "\n" + 'ADAPTACIÓN DINÁMICA|DYNAMIC ADAPTATION|ADAPTAÇÃO DINÂMICA|动态调节|動的調整\nAdaptación dinámica de potencia|Dynamic power adaptation|Adaptação dinâmica de potência|动态功率调节|動的電力調整\nTemperatura objetivo efectiva|Effective target temperature|Temperatura alvo efetiva|实际目标温度|実効目標温度\nTemperatura objetivo|Target temperature|Temperatura alvo|目标温度|目標温度\nGuardar adaptación|Save adaptation|Salvar adaptação|保存调节设置|調整設定を保存\nPPT sostenido|Sustained PPT|PPT sustentado|持续 PPT|持続 PPT\nVentiladores|Fans|Ventoinhas|风扇|ファン\nAutomático de fábrica|Factory automatic|Automático de fábrica|出厂自动控制|工場出荷時の自動制御\nServicio de adaptación sin confirmar|Adaptive service unverified|Serviço de adaptação não confirmado|调节服务未确认|調整サービス未確認\nControl experimental. Puede reducir el rendimiento. ¿Activar?|Experimental control. May reduce performance. Enable?|Controle experimental. Pode reduzir o desempenho. Ativar?|实验控制可能降低性能。启用？|実験的制御は性能を低下させる場合があります。有効化しますか？\nHay cambios de adaptación sin guardar. ¿Cerrar sin guardarlos?|Unsaved adaptive settings. Quit without saving?|Configurações não salvas. Sair sem salvar?|调节设置未保存。退出？|未保存の調整設定があります。保存せず終了しますか？'
ROWS += "\n" + 'Solo lectura|Read only|Somente leitura|只读|読み取り専用\nModo exclusivo: controles manuales bloqueados|Exclusive mode: manual controls locked|Modo exclusivo: controles manuais bloqueados|独占模式：手动控制已锁定|排他モード：手動操作ロック中\nControles manuales disponibles|Manual controls available|Controles manuais disponíveis|手动控制可用|手動操作利用可能\nWaiting to safely pause manual profile|Waiting to safely pause manual profile|Aguardando pausa segura do perfil manual|等待安全暂停手动配置|手動プロファイルの安全な一時停止を待機\nWaiting to safely restore manual profile|Waiting to safely restore manual profile|Aguardando restauração segura do perfil manual|等待安全恢复手动配置|手動プロファイルの安全な復元を待機'
ROWS += "\nVentiladores: control manual no validado|Fans: manual control not validated|Ventoinhas: controle manual não validado|风扇：手动控制未验证|ファン：手動制御未検証"
ROWS += '\nSolo AUTO / MAX / SMART · Sin escritura de curvas|AUTO / MAX / SMART only · No curve writes|Somente AUTO / MAX / SMART · Sem alterar curvas|仅 AUTO / MAX / SMART · 不写入曲线|AUTO / MAX / SMART のみ · カーブ書き込みなし\nActivación CPU (°C)|CPU trigger (°C)|Ativação CPU (°C)|CPU 启动温度 (°C)|CPU 作動温度 (°C)\nActivación GPU (°C)|GPU trigger (°C)|Ativação GPU (°C)|GPU 启动温度 (°C)|GPU 作動温度 (°C)\nHistéresis (°C)|Hysteresis (°C)|Histerese (°C)|回差 (°C)|ヒステリシス (°C)\nSesión supervisada: máximo 15 minutos. Las curvas permanecen intactas.|Supervised session: up to 15 minutes. Curves remain unchanged.|Sessão supervisionada: até 15 minutos. Curvas inalteradas.|监督会话：最多 15 分钟。曲线保持不变。|監視付きセッション：最大15分。カーブは変更しません。\nCurvas personalizadas: no disponibles para escritura.|Custom curves: writing unavailable.|Curvas personalizadas: gravação indisponível.|自定义曲线：不可写入。|カスタムカーブ：書き込み不可。\nDriver no disponible o kernel cambiado; consultar diagnóstico.|Driver unavailable or kernel changed; check diagnostics.|Driver indisponível ou kernel alterado; consulte o diagnóstico.|驱动不可用或内核已更改，请检查诊断。|ドライバー未使用またはカーネル変更。診断を確認してください。\nActivar control experimental supervisado? Mantén el equipo vigilado. La sesión termina en 15 minutos o al perder la interfaz.|Enable supervised experimental control? Keep watching the computer. The session ends after 15 minutes or loss of the interface.|Ativar controle experimental supervisionado? Vigie o computador. A sessão termina após 15 minutos ou perda da interface.|启用实验控制？请监视电脑。15 分钟后或界面失联时结束会话。|実験的な制御を有効にしますか？PCを監視してください。15分後または画面切断時に終了します。'
MAP={}
for line in ROWS.splitlines():
    a=line.split('|')
    if len(a)==5: MAP[a[0]]=dict(zip(TRANSLATION_ORDER,a))
# Single pass prevents replacement of already translated text.
import re
PAT=re.compile('|'.join(re.escape(k) for k in sorted(MAP,key=len,reverse=True)))
def tr(s):
    return PAT.sub(lambda m:MAP[m.group()][lang],s) if isinstance(s,str) and lang!='es' else s

def set_language(code):
    global lang
    if code not in LANGS: return
    FILE.parent.mkdir(parents=True,exist_ok=True)
    fd,p=tempfile.mkstemp(dir=FILE.parent)
    try:
        try:
            previous=json.loads(FILE.read_text())
            if not isinstance(previous,dict): previous={}
        except (OSError,ValueError): previous={}
        with os.fdopen(fd,'w') as f: json.dump({**previous,'language':code},f)
        os.replace(p,FILE); lang=code
    finally:
        if os.path.exists(p): os.unlink(p)

def install(tk):
    orig_init=tk.BaseWidget.__init__; orig_config=tk.Misc._configure
    def init(self,master,widgetName,cnf={},kw={},extra=()):
        cnf=dict(cnf); kw=dict(kw); original=kw.get('text',cnf.get('text'))
        if isinstance(original,str):
            self._gamin_original=original
            if 'text' in kw: kw['text']=tr(original)
            else: cnf['text']=tr(original)
        return orig_init(self,master,widgetName,cnf,kw,extra)
    def config(self,cmd,cnf,kw):
        if isinstance(cnf,dict) or isinstance(kw,dict):
            cnf=dict(cnf or {}) if cnf is None or isinstance(cnf,dict) else cnf
            kw=dict(kw or {})
            if isinstance(cnf,dict):
                original=kw.get('text',cnf.get('text'))
                if isinstance(original,str):
                    self._gamin_original=original
                    if 'text' in kw: kw['text']=tr(original)
                    else: cnf['text']=tr(original)
        return orig_config(self,cmd,cnf,kw)
    tk.BaseWidget.__init__=init; tk.Misc._configure=config

def refresh(widget):
    if hasattr(widget,'_gamin_original'):
        try: widget.configure(text=widget._gamin_original)
        except Exception: pass
    for c in widget.winfo_children(): refresh(c)

def install_dialogs(messagebox):
    for name in ('showinfo','showwarning','showerror','askyesno','askyesnocancel','askokcancel'):
        original=getattr(messagebox,name)
        def wrapped(title=None,message=None,_original=original,**options):
            return _original(tr(title),tr(message),**options)
        setattr(messagebox,name,wrapped)

for row in [
('Actualizar datos CPUFreq','Refresh CPUFreq data','Atualizar dados CPUFreq','刷新 CPUFreq 数据','CPUFreq データ更新'),
('Native AMD thermal regulation','Native AMD thermal regulation','Regulação térmica nativa AMD','AMD 原生温控','AMD ネイティブ温度制御'),
('Waiting to safely restore manual profile','Waiting to safely restore manual profile','Aguardando restauração segura','等待安全恢复手动配置','手動設定の安全な復元を待機'),
]:
    MAP[row[0]]=dict(zip(('es','en','pt','zh','ja'),row))
for row in [('Acerca de', 'About', 'Sobre', '关于', 'バージョン情報'), ('Desarrollado por', 'Developed by', 'Desenvolvido por', '开发者', '開発者'), ('Fecha de esta edición', 'Release date', 'Data desta edição', '发布日期', 'リリース日'), ('7 de diciembre de 2026', 'December 7, 2026', '7 de dezembro de 2026', '2026年12月7日', '2026年12月7日'), ('Edición Linux · Beta', 'Linux Edition · Beta', 'Edição Linux · Beta', 'Linux 版 · 测试版', 'Linux 版 · ベータ'), ('Monitorización y gestión térmica para Linux.', 'Thermal monitoring and management for Linux.', 'Monitoramento e gerenciamento térmico para Linux.', 'Linux 温度监控与管理。', 'Linux の温度監視と管理。'), ('Proyecto y marca', 'Project and brand', 'Projeto e marca', '项目与品牌', 'プロジェクトとブランド'), ('Créditos técnicos', 'Technical credits', 'Créditos técnicos', '技术鸣谢', '技術クレジット'), ('RyzenAdj, Linux CPUFreq, NVIDIA nvidia-smi y LenovoLegionLinux (según disponibilidad).', 'RyzenAdj, Linux CPUFreq, NVIDIA nvidia-smi and LenovoLegionLinux (where available).', 'RyzenAdj, Linux CPUFreq, NVIDIA nvidia-smi e LenovoLegionLinux (quando disponíveis).', 'RyzenAdj、Linux CPUFreq、NVIDIA nvidia-smi 和 LenovoLegionLinux（如可用）。', 'RyzenAdj、Linux CPUFreq、NVIDIA nvidia-smi、LenovoLegionLinux（利用可能な場合）。'), ('Versión experimental. Los controles dependen del hardware y no sustituyen las protecciones térmicas de fábrica.', 'Experimental version. Controls depend on hardware and do not replace factory thermal protection.', 'Versão experimental. Os controles dependem do hardware e não substituem a proteção térmica de fábrica.', '实验版本。控制功能取决于硬件，不能替代出厂温度保护。', '実験版。制御はハードウェアに依存し、工場出荷時の温度保護を代替しません。'), ('Página del proyecto', 'Project page', 'Página do projeto', '项目主页', 'プロジェクトページ')]:
    MAP[row[0]]=dict(zip(TRANSLATION_ORDER,row))
PAT=re.compile('|'.join(re.escape(k) for k in sorted(MAP,key=len,reverse=True)))
for row in [('Flotante','Floating','Flutuante','浮动','フローティング'),('Volver al panel','Back to dashboard','Voltar ao painel','返回面板','パネルに戻る'),('Opacidad','Opacity','Opacidade','不透明度','不透明度'),('Siempre visible','Always on top','Sempre visível','始终置顶','常に手前'),('Medidores','Meters','Medidores','仪表','メーター')]:
    MAP[row[0]]=dict(zip(TRANSLATION_ORDER,row))
PAT=re.compile('|'.join(re.escape(k) for k in sorted(MAP,key=len,reverse=True)))
for row in [('Intervenciones activas', 'Interventions enabled', 'Intervenções ativas', '干预已启用', '介入有効'), ('BYPASS · límites previos conservados', 'BYPASS · previous limits retained', 'BYPASS · limites anteriores mantidos', 'BYPASS · 保留先前限制', 'BYPASS · 以前の制限を保持'), ('Reactivar Gamín', 'Resume Gamín', 'Reativar Gamín', '恢复 Gamín', 'Gamín を再開'), ('BYPASS · monitorización pasiva', 'BYPASS · passive monitoring', 'BYPASS · monitoramento passivo', 'BYPASS · 被动监测', 'BYPASS · 監視のみ'), ('Límites anteriores conservados; no restablecidos', 'Previous limits retained; not reset', 'Limites anteriores mantidos; não redefinidos', '保留先前限制；未重置', '以前の制限を保持（未リセット）'), ('BYPASS: intervenciones bloqueadas.', 'BYPASS: interventions blocked.', 'BYPASS: intervenções bloqueadas.', 'BYPASS：已阻止干预。', 'BYPASS：介入をブロック。'), ('Reanudar la política guardada de Gamín?', 'Resume the saved Gamín policy?', 'Retomar a política salva do Gamín?', '恢复已保存的 Gamín 策略？', '保存した Gamín ポリシーを再開しますか？'), ('Pausar las intervenciones de Gamín, incluidas sus acciones de emergencia? Los límites ya aplicados se conservan. La protección de fábrica no cambia.', 'Pause Gamín interventions, including emergency actions? Applied limits are retained. Factory protection is unchanged.', 'Pausar intervenções do Gamín, inclusive ações de emergência? Os limites aplicados são mantidos. A proteção de fábrica não muda.', '暂停 Gamín 干预（包括紧急操作）？保留已应用的限制。出厂保护不变。', '緊急動作を含む Gamín の介入を停止しますか？適用済みの制限を保持し、工場出荷時の保護は変更しません。'), ('BYPASS: interventions paused', 'BYPASS: interventions paused', 'BYPASS: intervenções pausadas', 'BYPASS：干预已暂停', 'BYPASS：介入停止中')]:
    MAP[row[0]]=dict(zip(TRANSLATION_ORDER,row))
PAT=re.compile("|".join(re.escape(k) for k in sorted(MAP,key=len,reverse=True)))


for row in [
('Límites solicitados','Requested limits','Limites solicitados','请求的限制','要求した制限'),
('Límites aceptados por Linux','Limits accepted by Linux','Limites aceitos pelo Linux','Linux 接受的限制','Linux が受理した制限'),
('Frecuencia instantánea','Current frequency','Frequência instantânea','当前频率','現在の周波数'),
('Lectura no disponible','Reading unavailable','Leitura indisponível','读数不可用','読み取り不可'),
('Tamaño de vista previa','Preview size','Tamanho da prévia','预览大小','プレビューサイズ'),
('Tamaño','Size','Tamanho','大小','サイズ'),
('Orientación','Orientation','Orientação','方向','向き'),
('Vertical','Vertical','Vertical','垂直','縦'),
('Horizontal','Horizontal','Horizontal','水平','横'),
('Restaurar tamaño','Reset size','Redefinir tamanho','重置大小','サイズを戻す'),
]:
    MAP[row[0]]=dict(zip(TRANSLATION_ORDER,row))
PAT=re.compile('|'.join(re.escape(k) for k in sorted(MAP,key=len,reverse=True)))
