import argparse
import ctypes
from ctypes import wintypes
import json
import logging
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pyautogui
import pyperclip


ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.json"


class CheckinError(RuntimeError):
    pass


@dataclass
class MatchResult:
    center_x: int
    center_y: int
    score: float
    scale: float


def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        raise CheckinError(f"Missing config file: {CONFIG_PATH}")

    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def enable_dpi_awareness() -> None:
    if sys.platform != "win32":
        return

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def setup_logging(config: dict[str, Any]) -> logging.Logger:
    logs_dir = ROOT / config["runtime"].get("logs_dir", "logs")
    logs_dir.mkdir(parents=True, exist_ok=True)

    log_file = logs_dir / f"checkin-{datetime.now().strftime('%Y%m%d')}.log"
    logger = logging.getLogger("wechat_checkin")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    return logger


def save_screenshot(config: dict[str, Any], prefix: str) -> Path:
    screenshots_dir = ROOT / config["runtime"].get("screenshots_dir", "screenshots")
    screenshots_dir.mkdir(parents=True, exist_ok=True)
    path = screenshots_dir / f"{prefix}-{datetime.now().strftime('%Y%m%d-%H%M%S')}.png"
    pyautogui.screenshot(str(path))
    return path


def move_mouse_from_corners(logger: logging.Logger) -> None:
    if sys.platform != "win32":
        return

    point = wintypes.POINT()
    if not ctypes.windll.user32.GetCursorPos(ctypes.byref(point)):
        return

    screen_w = ctypes.windll.user32.GetSystemMetrics(0)
    screen_h = ctypes.windll.user32.GetSystemMetrics(1)
    near_left = point.x <= 2
    near_top = point.y <= 2
    near_right = point.x >= screen_w - 3
    near_bottom = point.y >= screen_h - 3

    if near_left or near_top or near_right or near_bottom:
        target_x = max(100, min(screen_w - 100, screen_w // 2))
        target_y = max(100, min(screen_h - 100, screen_h // 2))
        ctypes.windll.user32.SetCursorPos(target_x, target_y)
        logger.info("Moved mouse away from screen corner to avoid startup fail-safe")


def open_wechat(config: dict[str, Any], logger: logging.Logger) -> None:
    wechat_config = config["wechat"]

    if wechat_config.get("start_process_before_hotkey"):
        exe_path = wechat_config.get("exe_path")
        if exe_path:
            logger.info("Starting WeChat process: %s", exe_path)
            subprocess.Popen([exe_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(1)

    hotkey = wechat_config.get("open_hotkey", ["ctrl", "alt", "w"])
    logger.info("Opening WeChat with hotkey: %s", "+".join(hotkey))
    pyautogui.hotkey(*hotkey)
    time.sleep(float(wechat_config.get("open_wait_seconds", 3)))


def screenshot_bgr() -> np.ndarray:
    image = pyautogui.screenshot()
    image_rgb = np.array(image)
    return cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)


def find_template(
    template_path: Path,
    config: dict[str, Any],
    logger: logging.Logger,
) -> MatchResult | None:
    matching = config["matching"]
    threshold = float(matching.get("threshold", 0.82))
    scales = matching.get("scales", [1.0])
    retry_count = int(matching.get("retry_count", 3))
    retry_interval = float(matching.get("retry_interval_seconds", 1.5))

    if not template_path.exists():
        raise CheckinError(f"Template image does not exist: {template_path}")

    template = cv2.imread(str(template_path), cv2.IMREAD_COLOR)
    if template is None:
        raise CheckinError(f"Template image cannot be loaded: {template_path}")

    template_h, template_w = template.shape[:2]

    for attempt in range(1, retry_count + 1):
        screen = screenshot_bgr()
        screen_h, screen_w = screen.shape[:2]
        best: MatchResult | None = None

        for scale in scales:
            scaled_w = max(1, int(template_w * float(scale)))
            scaled_h = max(1, int(template_h * float(scale)))
            if scaled_w > screen_w or scaled_h > screen_h:
                continue

            resized = cv2.resize(template, (scaled_w, scaled_h), interpolation=cv2.INTER_AREA)
            result = cv2.matchTemplate(screen, resized, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)

            if best is None or max_val > best.score:
                best = MatchResult(
                    center_x=int(max_loc[0] + scaled_w / 2),
                    center_y=int(max_loc[1] + scaled_h / 2),
                    score=float(max_val),
                    scale=float(scale),
                )

        if best:
            logger.info(
                "Template %s attempt %s/%s best score %.3f at (%s,%s), scale %.2f",
                template_path.name,
                attempt,
                retry_count,
                best.score,
                best.center_x,
                best.center_y,
                best.scale,
            )

        if best and best.score >= threshold:
            return best

        if attempt < retry_count:
            time.sleep(retry_interval)

    return None


def execute_step(step: dict[str, Any], config: dict[str, Any], logger: logging.Logger) -> None:
    action = step.get("action", "click")
    name = step.get("name", action)
    optional = bool(step.get("optional", False))
    logger.info("Step started: %s", name)

    before_wait = float(step.get("before_wait_seconds", 0))
    if before_wait > 0:
        logger.info("Waiting %.1f seconds before step: %s", before_wait, name)
        time.sleep(before_wait)

    try:
        if action in {"type", "click_and_type"}:
            if action == "click_and_type":
                click_template(step, config, logger)

            text = step.get("text", "")
            if step.get("paste", True):
                pyperclip.copy(text)
                pyautogui.hotkey("ctrl", "v")
            else:
                pyautogui.write(text, interval=float(step.get("interval_seconds", 0.02)))

        elif action in {"click", "verify"}:
            if action == "click":
                click_template(step, config, logger)
            else:
                verify_template(step, config, logger)

        elif action == "hotkey":
            keys = step.get("keys", [])
            if not keys:
                raise CheckinError(f"Step {name} requires keys")
            pyautogui.hotkey(*keys)

        elif action == "press":
            key = step.get("key")
            if not key:
                raise CheckinError(f"Step {name} requires key")
            pyautogui.press(key)

        elif action == "wait":
            pass

        else:
            raise CheckinError(f"Unsupported step action: {action}")

    except CheckinError:
        if optional:
            logger.warning("Optional step skipped: %s", name)
        else:
            raise

    time.sleep(float(step.get("after_wait_seconds", 0.5)))
    logger.info("Step finished: %s", name)


def verify_template(
    step: dict[str, Any],
    config: dict[str, Any],
    logger: logging.Logger,
) -> MatchResult:
    name = step.get("name", step.get("action", "step"))
    template_name = step.get("template")
    if not template_name:
        raise CheckinError(f"Step {name} requires a template")

    match = find_template(ROOT / "assets" / template_name, config, logger)
    if not match:
        raise CheckinError(f"Template not found for step {name}: {template_name}")

    return match


def click_template(step: dict[str, Any], config: dict[str, Any], logger: logging.Logger) -> None:
    match = verify_template(step, config, logger)
    duration = float(config["matching"].get("move_duration_seconds", 0.15))
    pyautogui.moveTo(match.center_x, match.center_y, duration=duration)
    pyautogui.click()


def sleep_windows(logger: logging.Logger) -> None:
    logger.info("Requesting Windows sleep")
    try:
        ctypes.windll.PowrProf.SetSuspendState(False, False, False)
    except Exception as exc:
        raise CheckinError(f"Failed to put Windows to sleep: {exc}") from exc


def run_once(
    config: dict[str, Any],
    logger: logging.Logger,
    no_sleep: bool,
    start_delay_seconds: float = 0,
    stop_after_step: int | None = None,
) -> int:
    if not config.get("enabled", True):
        logger.info("Automation is disabled by config")
        return 0

    pyautogui.FAILSAFE = bool(config["runtime"].get("pyautogui_failsafe", False))
    pyautogui.PAUSE = 0.05

    try:
        if start_delay_seconds > 0:
            logger.info("Waiting %.1f seconds before starting", start_delay_seconds)
            time.sleep(start_delay_seconds)

        logger.info("Check-in run started")
        open_wechat(config, logger)
        time.sleep(float(config["runtime"].get("pause_before_steps_seconds", 0.5)))

        steps = config.get("steps", [])
        if stop_after_step is not None:
            if stop_after_step < 1:
                raise CheckinError("--stop-after-step must be 1 or greater")
            logger.info("Trial mode enabled: stopping after step %s", stop_after_step)
            steps = steps[:stop_after_step]

        for index, step in enumerate(steps, start=1):
            logger.info("Running step %s/%s", index, len(config.get("steps", [])))
            execute_step(step, config, logger)

        if config["runtime"].get("save_success_screenshot", False):
            path = save_screenshot(config, "success")
            logger.info("Saved success screenshot: %s", path)

        logger.info("Check-in run succeeded")
        return 0

    except Exception as exc:
        logger.exception("Check-in run failed: %s", exc)
        if config["runtime"].get("save_failure_screenshot", True):
            try:
                path = save_screenshot(config, "failure")
                logger.info("Saved failure screenshot: %s", path)
            except Exception as screenshot_exc:
                logger.warning("Failed to save failure screenshot: %s", screenshot_exc)
        return 1

    finally:
        if not no_sleep and config["power"].get("sleep_after_finish", True):
            delay = int(config["power"].get("sleep_delay_seconds", 20))
            logger.info("Sleeping in %s seconds", delay)
            time.sleep(delay)
            sleep_windows(logger)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="Run one check-in flow now.")
    parser.add_argument("--no-sleep", action="store_true", help="Do not sleep after this run.")
    parser.add_argument(
        "--start-delay-seconds",
        type=float,
        default=0,
        help="Wait this many seconds before opening WeChat and running steps.",
    )
    parser.add_argument(
        "--stop-after-step",
        type=int,
        default=None,
        help="Stop after this 1-based step number. Useful for trial runs.",
    )
    return parser.parse_args()


def main() -> int:
    enable_dpi_awareness()
    args = parse_args()
    config = load_config()
    logger = setup_logging(config)
    move_mouse_from_corners(logger)

    if not args.once:
        logger.warning("No mode was specified. Running once by default.")

    return run_once(
        config,
        logger,
        no_sleep=args.no_sleep,
        start_delay_seconds=args.start_delay_seconds,
        stop_after_step=args.stop_after_step,
    )


if __name__ == "__main__":
    raise SystemExit(main())
