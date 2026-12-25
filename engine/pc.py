"""The PC part. Windows starts it one minute after every 15-minute candle, without a window. What it did is in pc_log.txt.
  python -m engine.pc --install     switch it on
  python -m engine.pc --remove      switch it off
  python -m engine.pc               one run now"""
import contextlib
import datetime as dt
import pathlib
import subprocess
import sys
import traceback

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOG, TASK = ROOT / "pc_log.txt", "Sweep Watch"


def shell(command):
    p = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", "$ErrorActionPreference='Stop'; " + command], capture_output=True, text=True)
    if p.returncode:
        sys.exit(p.stderr.strip()[-600:])
    return p.stdout.strip()


def install():
    quote = lambda x: "'" + str(x).replace("'", "''") + "'"
    pyw = pathlib.Path(sys.executable).with_name("pythonw.exe")
    shell(f"$a = New-ScheduledTaskAction -Execute {quote(pyw)} -Argument '-X utf8 -m engine.pc' -WorkingDirectory {quote(ROOT)};"
          "$t = New-ScheduledTaskTrigger -Once -At (Get-Date).Date.AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 15);"
          "$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 5);"
          f"Register-ScheduledTask -TaskName {quote(TASK)} -Action $a -Trigger $t -Settings $s -Force | Out-Null")
    print("Switched on. It runs one minute after every 15-minute candle while you are signed in to Windows.")


def market_open(now):
    """Friday 23:00 to Sunday 21:59 UTC the market is closed."""
    return not (now.weekday() == 5 or now.weekday() == 4 and now.hour >= 23 or now.weekday() == 6 and now.hour < 22)


def main():
    if "--install" in sys.argv:
        return install()
    if "--remove" in sys.argv:
        shell(f"Unregister-ScheduledTask -TaskName '{TASK}' -Confirm:$false")
        return print("Switched off.")
    if LOG.exists() and LOG.stat().st_size > 1_000_000:
        LOG.write_text(LOG.read_text(encoding="utf-8")[-200_000:], encoding="utf-8")
    with LOG.open("a", encoding="utf-8") as f, contextlib.redirect_stdout(f), contextlib.redirect_stderr(f):
        print(f"\n{dt.datetime.now():%Y-%m-%d %H:%M:%S}")
        if not market_open(dt.datetime.now(dt.timezone.utc)):
            return print("market closed")
        try:
            from . import scan, shared
            scan.main(["--send", "--publish", "--runner", "pc"])
            shared.git("gc", "--auto", "--quiet")
        except Exception:
            traceback.print_exc()


if __name__ == "__main__":
    main()
