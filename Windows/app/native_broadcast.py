"""Open only the exact existing native OBS broadcast setup; never create or start an event."""
import subprocess, sys, threading, json
from pathlib import Path
from obs import Problem

_guard=threading.Lock()
_errors={
 'OBS_NOT_FOUND':'OBS is not running in the same Windows session as OnCue. Open OBS and try again.',
 'OBS_MULTIPLE':'More than one OBS instance is running. Leave only the one you want to control.',
 'OBS_BROADCAST_BUTTON_NOT_FOUND':'OBS Manage Broadcast control was not detected. Make sure the Controls dock is visible and the YouTube account is connected in OBS.',
 'OBS_BUTTON_ACTION_UNAVAILABLE':'OBS exposed the Manage Broadcast control, but Windows could not activate it. Run OBS and OnCue normally at the same permission level.',
 'OBS_DIALOG_NOT_CONFIRMED':'OBS broadcast setup did not confirm opening. Check the OBS window; nothing was created.',
 'OBS_ACCESSIBILITY_UNAVAILABLE':'Windows could not read OBS accessibility controls. Run OBS and OnCue in the same desktop session.'
}
def open_dialog():
    if sys.platform!='win32': raise Problem('Native OBS broadcast setup requires Windows.')
    if not _guard.acquire(blocking=False): raise Problem('OBS broadcast setup is already being requested.')
    try:
        helper=Path(__file__).with_name('BroadcastBridge.exe')
        if not helper.is_file(): raise Problem('OnCue broadcast bridge is missing. Reinstall the current PC version.')
        try:
            result=subprocess.run([str(helper),'--open'],capture_output=True,text=True,timeout=17,creationflags=subprocess.CREATE_NO_WINDOW)
        except (OSError,subprocess.TimeoutExpired):
            raise Problem('Could not confirm OBS broadcast setup opened. Check the OBS window; nothing was created.')
        code=result.stdout.strip().splitlines()[-1] if result.stdout.strip() else ''
        if result.returncode==0 and code in ('ONCUE_OPEN_OK','ONCUE_ALREADY_OPEN'):
            return {'message':'OBS broadcast setup is open on your PC. Finish in the native dialog; no separate event was created.'}
        raise Problem(_errors.get(code,'OBS broadcast bridge could not confirm the native dialog. No event was created.'))
    finally:
        _guard.release()

def native_form(command, data):
    if command not in ('form','apply','tab','commit'): raise Problem('Unknown native broadcast command.')
    if sys.platform!='win32': raise Problem('Native OBS broadcast setup requires Windows.')
    helper=Path(__file__).with_name('BroadcastBridge.exe')
    if not helper.is_file(): raise Problem('Update the Windows companion.')
    if command=='apply':
        valid={'title','description','privacy','category','kidsNo','kidsYes','remember','dvr','video360','schedule','latency'}
        if not data or any(k not in valid for k in data): raise Problem('Invalid broadcast fields.')
    if command=='commit' and (data.get('action') not in ('cancel','create','start') or data.get('confirm')!=data.get('action')):
        raise Problem('Explicit confirmation required.')
    if command=='tab' and data.get('tab') not in ('new','existing'): raise Problem('Invalid tab.')
    with _guard:
        try:
            result=subprocess.run([str(helper),'--'+command],input=json.dumps(data,ensure_ascii=True),capture_output=True,text=True,encoding='utf-8',timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
            reply=json.loads(result.stdout)
        except (OSError,subprocess.TimeoutExpired,ValueError):
            raise Problem('OBS did not confirm the request. Check the native dialog before retrying.')
        if result.returncode!=0 or not isinstance(reply,dict) or reply.get('error'):
            raise Problem(reply.get('error','OBS native request failed.') if isinstance(reply,dict) else 'OBS native request failed.')
        return reply
