//! Opens the panel in a window of its own: a browser without tabs or an address bar.

use std::path::PathBuf;
use std::process::{Command, Stdio};

/// Browsers that can show one page as an app, best first.
fn browsers() -> Vec<PathBuf> {
    let mut out = Vec::new();
    if cfg!(windows) {
        for app in [
            r"Microsoft\Edge\Application\msedge.exe",
            r"Google\Chrome\Application\chrome.exe",
        ] {
            for root in ["ProgramFiles(x86)", "ProgramFiles", "LocalAppData"] {
                out.extend(std::env::var_os(root).map(|r| PathBuf::from(r).join(app)));
            }
        }
    } else if cfg!(target_os = "macos") {
        for app in ["Google Chrome", "Microsoft Edge", "Chromium"] {
            out.push(format!("/Applications/{app}.app/Contents/MacOS/{app}").into());
        }
    } else {
        let names = [
            "google-chrome",
            "google-chrome-stable",
            "chromium",
            "chromium-browser",
            "microsoft-edge",
        ];
        let path = std::env::var_os("PATH").unwrap_or_default();
        for name in names {
            out.extend(std::env::split_paths(&path).map(|p| p.join(name)));
        }
    }
    out.retain(|p| p.is_file());
    out
}

/// Open the panel. False when there is no browser that can, so the person has to.
///
/// It gets a profile of its own, or a browser that is already open would
/// ignore the size of the window and slow the page down in the background.
pub fn open(url: &str) -> bool {
    let profile = std::env::temp_dir().join("lux-push2-window");
    browsers().into_iter().any(|browser| {
        Command::new(browser)
            .arg(format!("--app={url}"))
            .arg(format!("--user-data-dir={}", profile.display()))
            .args([
                "--window-size=1180,890",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-background-timer-throttling",
                "--disable-renderer-backgrounding",
                "--disable-backgrounding-occluded-windows",
            ])
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .is_ok()
    })
}
