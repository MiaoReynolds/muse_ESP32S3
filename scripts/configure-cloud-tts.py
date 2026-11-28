"""Local masked credential entry; validate once before enabling paid cloud TTS."""
import json
import importlib
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
import tts_credentials
import volcengine_tts
import minimax_tts

ROOT = Path(__file__).resolve().parent.parent
PROFILES = {
    'MiniMax 可爱精灵 · 普通话 · Speech 2.8 HD': {'cloud_service': 'minimax', 'speech_model': 'speech-2.8-hd', 'speaker_id': 'Chinese (Mandarin)_Cute_Spirit'},
    'MiniMax 柔软少女 · 普通话 · Speech 2.8 HD': {'cloud_service': 'minimax', 'speech_model': 'speech-2.8-hd', 'speaker_id': 'Chinese (Mandarin)_Soft_Girl'},
    'MiniMax 甜美女声 · 普通话 · Speech 2.8 HD': {'cloud_service': 'minimax', 'speech_model': 'speech-2.8-hd', 'speaker_id': 'Chinese (Mandarin)_Sweet_Lady'},
    'BytePlus Daisy · TTS 2.0': {'cloud_service': 'byteplus', 'resource_id': 'seed-tts-2.0', 'speaker_id': 'zh_female_yuanqi_uranus_bigtts'},
    'BytePlus Mabel · TTS 2.0': {'cloud_service': 'byteplus', 'resource_id': 'seed-tts-2.0', 'speaker_id': 'zh_female_mizai_uranus_bigtts'},
    '火山引擎 樱桃丸子 1.0': {'cloud_service': 'volcengine', 'resource_id': 'seed-tts-1.0'},
    '火山引擎 樱桃丸子 2.0': {'cloud_service': 'volcengine', 'resource_id': 'seed-tts-2.0'},
}
root = tk.Tk()
root.title('Muse - MiniMax 中文语音配置')
root.geometry('640x455')
root.attributes('-topmost', True)
frame = ttk.Frame(root, padding=20)
frame.pack(fill='both', expand=True)
ttk.Label(frame, text='密钥只在本机使用，使用 Windows DPAPI 加密保存。', wraplength=580).pack(anchor='w')
ttk.Label(frame, text='验证会调用一次收费/试用语音接口；成功后启用云端朗读。', wraplength=580).pack(anchor='w', pady=(0, 12))
model = tk.StringVar(value='MiniMax 可爱精灵 · 普通话 · Speech 2.8 HD')
ttk.Combobox(frame, textvariable=model, state='readonly', width=55,
             values=list(PROFILES)).pack(anchor='w')
mode = tk.StringVar(value='API Key（新版控制台）')
ttk.Combobox(frame, textvariable=mode, state='readonly', width=55,
             values=['API Key（新版控制台）', 'AppID + Access Token（旧版控制台）']).pack(anchor='w', pady=8)
entries = {}
for name in ('API Key', 'AppID', 'Access Token'):
    row = ttk.Frame(frame)
    row.pack(fill='x', pady=4)
    ttk.Label(row, text=name, width=15).pack(side='left')
    entry = ttk.Entry(row, show='*' if name != 'AppID' else '')
    entry.pack(side='left', fill='x', expand=True)
    entries[name] = entry
ttk.Label(frame, text='新控制台只填写 API Key；旧控制台填写 AppID 和 Access Token。', wraplength=580).pack(anchor='w', pady=8)
status = tk.StringVar(value='配置前请先开通对应模型和音色，确认试用或计费状态。')
ttk.Label(frame, textvariable=status, wraplength=580).pack(anchor='w', pady=6)

def finished(ok, reason=''):
    button.config(state='normal')
    if ok:
        for entry in entries.values():
            entry.delete(0, 'end')
        status.set('验证通过，所选云端音色已启用。电脑服务会在下一次请求读取配置。')
        messagebox.showinfo('Muse', '配置成功。可在开发板发起问答试听。')
    else:
        status.set('验证未通过：' + reason + '。原来的音色保持可用。')

def run(credentials, profile):
    try:
        client = minimax_tts if profile['cloud_service'] == 'minimax' else volcengine_tts
        raw = client.synthesize('你好呀，很高兴和你聊天，今天也要开开心心哦。', profile, credentials)
        normalized = subprocess.run(['C:/ffmpeg/bin/ffmpeg.exe', '-v', 'error', '-i', 'pipe:0', '-ac', '1',
                                     '-ar', '24000', '-codec:a', 'libmp3lame', '-b:a', '24k', '-f', 'mp3', 'pipe:1'],
                                    input=raw, check=True, capture_output=True, timeout=15,
                                    creationflags=subprocess.CREATE_NO_WINDOW).stdout
        if not 0 < len(normalized) <= 384 * 1024:
            raise ValueError('audio exceeds device limit')
        path = ROOT / 'config/tts-voice.json'
        settings = json.loads(path.read_text(encoding='utf-8-sig'))
        settings.pop('speaker_id', None)
        settings.pop('resource_id', None)
        settings.pop('speech_model', None)
        settings.update(profile, provider=profile['cloud_service'], fallback_local=True)
        tts_credentials.save(credentials)
        temporary = path.with_suffix('.json.tmp')
        temporary.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding='utf-8')
        temporary.replace(path)
        name = {'minimax': 'minimax-api-test.mp3', 'byteplus': 'daisy-api-test.mp3', 'volcengine': 'yingtaowanzi-api-test.mp3'}[profile['cloud_service']]
        (ROOT / 'output' / name).write_bytes(normalized)
        (ROOT / 'logs/cloud-tts-setup-result.json').write_text(json.dumps({'ok': True, **profile}), encoding='utf-8')
        root.after(0, lambda: finished(True))
    except Exception as error:
        reason = str(error) if isinstance(error, volcengine_tts.CloudTTSError) else type(error).__name__
        (ROOT / 'logs/cloud-tts-setup-result.json').write_text(json.dumps({'ok': False, 'reason': reason}), encoding='utf-8')
        root.after(0, lambda reason=reason: finished(False, reason))

def submit():
    importlib.reload(volcengine_tts)
    importlib.reload(minimax_tts)
    credentials = ({'api_key': entries['API Key'].get().strip()} if mode.get().startswith('API') else
                   {'app_id': entries['AppID'].get().strip(), 'access_token': entries['Access Token'].get().strip()})
    if any(not value or len(value) > 8192 or any(c.isspace() for c in value) for value in credentials.values()):
        status.set('请填写所选鉴权方式的完整凭据，不要包含空白字符。')
        return
    profile = dict(PROFILES[model.get()])
    credentials['service'] = profile['cloud_service']
    if profile['cloud_service'] in ('byteplus', 'minimax') and not credentials.get('api_key'):
        status.set('MiniMax / BytePlus 请使用对应服务的 API Key。')
        return
    button.config(state='disabled')
    status.set('正在验证并生成试听，请稍候……')
    threading.Thread(target=run, args=(credentials, profile), daemon=True).start()

button = ttk.Button(frame, text='验证一次并启用所选音色', command=submit)
button.pack(anchor='w', pady=8)
root.mainloop()
