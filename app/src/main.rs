//! Lostvayne's own window: shows the launch at once, starts the assistant, then opens its page.
#![windows_subsystem = "windows"]

use std::{
    fs,
    net::{TcpStream, ToSocketAddrs},
    os::windows::process::CommandExt,
    path::PathBuf,
    process::Command,
    time::Duration,
};

use serde_json::{json, Value};
use tauri::{
    webview::{Color, NewWindowResponse, PermissionKind, PermissionResponse},
    Manager, Url, WebviewUrl, WebviewWindow, WebviewWindowBuilder,
};

const HIDDEN: u32 = 0x0800_0000 | 0x0000_0200; // no console window; not stopped together with this one

/// The folder with the assistant in it: this program's own folder, or one above it.
fn root() -> Option<PathBuf> {
    let me = std::env::current_exe().ok()?;
    me.ancestors().skip(1).find(|d| d.join(".venv/Scripts/pythonw.exe").is_file()).map(PathBuf::from)
}

fn launch_file() -> PathBuf {
    let own = std::env::var_os("OPENJARVIS_HOME").map(PathBuf::from);
    own.unwrap_or_else(|| PathBuf::from(std::env::var_os("USERPROFILE").unwrap_or_default()).join(".openultron")).join("launch.json")
}

fn is_local(url: &Url) -> bool {
    matches!(url.host_str(), Some("localhost" | "127.0.0.1" | "tauri.localhost" | "ipc.localhost"))
}

fn answers(url: &Url) -> bool {
    let at = (url.host_str().unwrap_or("127.0.0.1"), url.port_or_known_default().unwrap_or(80));
    at.to_socket_addrs().is_ok_and(|mut all| all.any(|a| TcpStream::connect_timeout(&a, Duration::from_millis(400)).is_ok()))
}

/// Where the page is, when everything runs.
fn page(state: &Value) -> Option<Url> {
    let url = Url::parse(state["url"].as_str()?).ok()?;
    (state["ready"] == true && is_local(&url) && answers(&url)).then_some(url)
}

fn read() -> Value {
    fs::read_to_string(launch_file()).ok().and_then(|s| serde_json::from_str(&s).ok()).unwrap_or(Value::Null)
}

/// Starts the assistant. A second copy notices the first one and leaves by itself.
fn start() -> Result<(), String> {
    let root = root().ok_or("The assistant's folder was not found. Keep Lostvayne.exe in it.")?;
    Command::new(root.join(".venv/Scripts/pythonw.exe"))
        .args(["-m", "ultron.ultron_desktop", "--app"])
        .current_dir(&root)
        .creation_flags(HIDDEN)
        .spawn()
        .map(|_| ())
        .map_err(|e| format!("It could not be started: {e}"))
}

#[link(name = "user32")]
extern "system" {
    fn LoadImageW(program: isize, name: *const u16, kind: u32, wide: i32, high: i32, how: u32) -> isize;
    fn SendMessageW(window: isize, message: u32, which: usize, what: isize) -> isize;
}
#[link(name = "kernel32")]
extern "system" {
    fn GetModuleHandleW(name: *const u16) -> isize;
}

/// The taskbar and Alt+Tab ask a window for its large icon. Tauri gives it only the small one, and the taskbar stayed empty.
fn show_icon(window: &WebviewWindow) {
    const OWN: usize = 32512; // under this number the build puts icons/icon.ico into the program
    const SET_ICON: u32 = 0x0080;
    const ICON: u32 = 1;
    const SHARED: u32 = 0x8000;
    if let Ok(hwnd) = window.hwnd() {
        for (which, size) in [(0, 16), (1, 48)] {
            unsafe {
                let icon = LoadImageW(GetModuleHandleW(std::ptr::null()), OWN as *const u16, ICON, size, size, SHARED);
                if icon != 0 {
                    SendMessageW(hwnd.0 as isize, SET_ICON, which, icon);
                }
            }
        }
    }
}

fn outside(url: &Url) {
    if matches!(url.scheme(), "http" | "https") {
        let _ = Command::new("rundll32.exe").args(["url.dll,FileProtocolHandler", url.as_str()]).spawn();
    }
}

#[tauri::command(async)]
fn status() -> Value {
    let mut state = read();
    let ready = page(&state).is_some();
    if !state.is_object() {
        state = json!({});
    }
    state["ready"] = json!(ready);
    state
}

#[tauri::command(async)]
fn enter(window: WebviewWindow) -> bool {
    page(&read()).is_some_and(|url| window.navigate(url).is_ok())
}

#[tauri::command(async)]
fn retry() -> Result<(), String> {
    start()
}

fn main() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _, _| {
            if let Some(w) = app.get_webview_window("main") {
                let _ = w.unminimize();
                let _ = w.show();
                let _ = w.set_focus();
            }
        }))
        .invoke_handler(tauri::generate_handler![status, enter, retry])
        .setup(|app| {
            let running = page(&read());
            if running.is_none() {
                let _ = fs::remove_file(launch_file()); // left over from last time
                let _ = start(); // the launch page tells when nothing comes of it
            }
            // From the widget or the tray it opens at once. The shortcut always gets the launch, also when it is running already.
            let direct = std::env::args().any(|a| a == "--open");
            let first = running.filter(|_| direct).map_or_else(|| WebviewUrl::App("index.html".into()), WebviewUrl::External);
            // Never larger than the free part of the screen, or the typing bar is below its edge. 40 is the title bar.
            let room = app.primary_monitor().ok().flatten().map_or((1240.0, 800.0), |m| {
                let size = m.work_area().size.to_logical::<f64>(m.scale_factor());
                (size.width - 16.0, size.height - 40.0)
            });
            let window = WebviewWindowBuilder::new(app, "main", first)
                .title("Lostvayne")
                .inner_size(1240.0_f64.min(room.0), 800.0_f64.min(room.1))
                .min_inner_size(420.0, 520.0)
                .center()
                .background_color(Color(5, 1, 2, 255))
                .additional_browser_args("--disable-features=msWebOOUI,msPdfOOUI --autoplay-policy=no-user-gesture-required")
                .on_navigation(|url| is_local(url) || { outside(url); false })
                .on_new_window(|url, _| { outside(&url); NewWindowResponse::Deny })
                .on_permission_request(|webview, kind| {
                    let own = webview.url().is_ok_and(|u| is_local(&u));
                    if own && matches!(kind, PermissionKind::Microphone) { PermissionResponse::Allow } else { PermissionResponse::Default }
                })
                .build()?;
            show_icon(&window);
            Ok(())
        });
    if let Err(e) = app.run(tauri::generate_context!()) {
        let _ = fs::write(launch_file().with_file_name("app-error.txt"), e.to_string());
    }
}
