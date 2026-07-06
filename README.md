# 自动化群打卡

Windows desktop automation for opening WeChat with a global hotkey, finding UI elements by image templates, clicking through a configurable check-in flow, logging the result, and optionally putting the computer back to sleep.

## Quick Start

1. In WeChat PC, set the global shortcut for opening WeChat to `Ctrl + Alt + W`.
2. Double-click `setup.bat` to install Python dependencies.
3. Double-click `trial_run.bat` to test the check-in flow (steps 1-8, no sleep).
4. Follow **Manual Scheduled Task Setup** below to create your own scheduled tasks.

## Manual Scheduled Task Setup

**Why manual?** Because wake-from-sleep behavior varies across PCs (BIOS, Modern Standby, power plans, etc.). Manually configuring tasks lets you debug and adjust until it works reliably on your specific machine.

### Step 1: Check your Python command

Open a terminal and run one of these to verify Python is available:

```powershell
python --version
# or
py --version
```

Note which one works. The rest of this guide assumes `python` works.

### Step 2: Create a scheduled task

1. Press **Win + S**, type **Task Scheduler**, and open it.
2. In the left panel, click **Task Scheduler Library**.
3. In the right panel, click **Create Task...** (NOT "Create Basic Task").

#### General tab
- **Name**: `WeChatCheckin-08` (or whatever you like)
- **Description**: Auto check-in at 8:00
- **Security options**: Select **Run only when user is logged in**
  - ⚠️ UI automation (clicking the screen) cannot run from a hidden/non-interactive session. The user must be logged in.
- **Configure for**: Select your Windows version (e.g., Windows 10)

#### Triggers tab
- Click **New...**
- **Begin the task**: On a schedule
- **Settings**: Daily
- **Start**: Set the date and time (e.g., `08:00:00`)
- **Repeat task every**: (leave unchecked for daily)
- **Enabled**: ☑️ checked
- Click **OK**

> For multiple check-in times, create one task per time (e.g., `08:00`, `12:00`, `18:00`, `22:00`).

#### Actions tab
- Click **New...**
- **Action**: Start a program
- **Program/script**: Click **Browse...** and select your Python executable
  - Usually found at: `C:\Users\<YourName>\AppData\Local\Programs\Python\Python311\python.exe`
  - Or if you use `py` launcher: `C:\Windows\py.exe`
- **Add arguments**: Paste the full command line:

  ```
  "E:\YuanChengPC\main.py" --once
  ```
  Adjust the path to match your actual `main.py` location.
  
  - If you use `py` instead of `python`, add `-3` before the script path:
  ```
  -3 "E:\YuanChengPC\main.py" --once
  ```

- **Start in**: `E:\YuanChengPC` (the folder containing `main.py`)
- Click **OK**

#### Conditions tab
- ☑️ **Wake the computer to run this task** — this is the key checkbox for waking from sleep!
- ☑️ **Start only if the following network connection is available** — (optional, usually not needed)
- **Power**: Check what works for your setup
  - ☑️ **Start the task only if the computer is on AC power** — (some laptops may need this for wake to work)

#### Settings tab
- **Allow task to be run on demand**: ☑️ checked (useful for testing)
- **If the task fails, restart every**: `1 minute` (optional, up to 3 times)
- **If the task is not scheduled to run again, delete it after**: (leave unchecked)
- **If the running task does not end when requested, force it to stop**: (optional)
- Click **OK**

### Step 3: Test the task

1. In Task Scheduler, right-click your task → **Run**.
2. Watch the screen. WeChat should open and the automation should run.
3. Check the `logs/` folder for log files to confirm success or failure.

### Step 4: Test wake from sleep (if you need it)

1. Put your PC to sleep manually.
2. Wait until the trigger time.
3. Check if the PC auto-wakes and runs the script.

If it doesn't wake automatically:
- **Windows 10/11**: Go to **Control Panel → Power Options → Change plan settings → Change advanced power settings → Sleep → Allow wake timers → Enable**.
- **Modern Standby (S0)**: Some newer laptops use Modern Standby instead of traditional S3 sleep. On these, wake timers may not work. Check `powercfg /a` in a terminal.
- **BIOS**: Some BIOS have an option to block wake timers. Check your motherboard/BIOS settings.

### Step 5: Duplicate for other times

Once one task works, right-click it → **Duplicate** (or export and re-import), then change the trigger time for each check-in slot.

## Full Command Reference

The script is called like this:

```powershell
python "E:\YuanChengPC\main.py" --once
```

Options:
- `--once` — Run the full check-in flow once (required)
- `--no-sleep` — Do NOT put the PC to sleep after finishing (useful for testing)
- `--start-delay-seconds 30` — Wait 30 seconds before starting (gives you time to move the mouse away)
- `--stop-after-step 8` — Stop after step 8 (useful for partial testing)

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
- Enable wake timers in Windows power settings if you want the PC to wake from sleep.
- If the machine is truly locked, UI automation may be unreliable. The best setup is logged-in desktop with no password requirement after wake.
- Test with `--no-sleep` until the check-in flow is stable.
- `runtime.pyautogui_failsafe` is disabled by default for unattended runs. Set it to `true` in `config.json` while debugging if you want the top-left mouse corner to abort automation.
