# 自动化群打卡

Windows desktop automation for opening WeChat with a global hotkey, finding UI elements by image templates, clicking through a configurable check-in flow, logging the result, and optionally putting the computer back to sleep.

## Quick Start

1. In WeChat PC, set the global shortcut for opening WeChat to `Ctrl + Alt + W`.
2. Double-click `一键配置.bat` or `setup.bat` to install dependencies and scheduled tasks.
3. Double-click `试运行.bat` or `trial_run.bat` to wait 30 seconds, run steps 1-8, and stop without sleep.

Manual dependency install:

   ```powershell
   python -m pip install -r requirements.txt
   ```

Manual full test:

   ```powershell
   python .\main.py --once --no-sleep
   ```

Manual scheduled task install:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\install_task.ps1
   ```

Trial run command:

```powershell
python .\main.py --once --no-sleep --start-delay-seconds 30 --stop-after-step 8
```

## Template Images

Each step in `config.json` points to an image under `assets/`. The script screenshots the current screen, searches for that template, and clicks its center.

Good templates are small crops of the actual button/icon/text plus a little surrounding area. Avoid full-screen images.

Required templates for the current flow:

- `image01.png`: search bar
- `image02.png`: recent mini program result
- `image03.png`: joined check-ins
- `image04.png`: hospital intern check-in
- `image05.png`: check-in button
- `image06.png`: previous filled information
- `image07.png`: confirm previous information prompt
- `image08.png`: location button
- `image09.png`: hospital location
- `image10.png`: location confirm button
- `image11.png`: confirm check-in button
- `image12.png`: final confirm button
- `image13.png`: close mini program button

## Important Windows Notes

- The scheduled task must run while the Windows user is logged in, because UI automation cannot click the desktop from a non-interactive session.
- Enable wake timers in Windows power settings.
- If the machine is truly locked, UI automation may be unreliable. The best setup is logged-in desktop with no password requirement after wake.
- Test with `--no-sleep` until the check-in flow is stable.
- `runtime.pyautogui_failsafe` is disabled by default for unattended runs. Set it to `true` while debugging if you want the top-left mouse corner to abort automation.
