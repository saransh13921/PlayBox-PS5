"""Offline speech through Windows System.Speech (PowerShell). Commands are matched in the UI against a fixed list."""
import threading

from . import sysinfo

_LISTEN = r"""Add-Type -AssemblyName System.Speech
$c=$null
try{$c=[System.Globalization.CultureInfo]::GetCultureInfo('@LANG@')}catch{}
try{$e=New-Object System.Speech.Recognition.SpeechRecognitionEngine($c)}catch{$e=New-Object System.Speech.Recognition.SpeechRecognitionEngine}
$e.SetInputToDefaultAudioDevice()
$e.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
$r=$e.Recognize([TimeSpan]::FromSeconds(8))
if($r){Write-Output $r.Text}"""


def listen(lang):
    return sysinfo.ps(_LISTEN.replace("@LANG@", "hi-IN" if lang == "hi" else "en-US"), 20)


def speak(text):
    t = (text or "")[:400]
    if t:
        cmd = "Add-Type -AssemblyName System.Speech;$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;$s.Speak([Console]::In.ReadToEnd())"
        threading.Thread(target=lambda: sysinfo.ps(cmd, 40, stdin=t), daemon=True).start()
