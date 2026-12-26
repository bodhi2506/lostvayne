fn main() {
    // Only the launch page inside this program may call these, never the page of the local server.
    let commands = tauri_build::AppManifest::new().commands(&["status", "enter", "retry"]);
    tauri_build::try_build(tauri_build::Attributes::new().app_manifest(commands)).expect("build");
}
