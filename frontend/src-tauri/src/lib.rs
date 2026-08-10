use std::sync::Mutex;
use tauri::{Emitter, Manager, RunEvent};
use tauri::menu::{Menu, MenuItem};
use tauri::tray::TrayIconBuilder;
use tauri_plugin_shell::{process::CommandChild, ShellExt};

struct BackendChild(Mutex<Option<CommandChild>>);

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_notification::init())
        .plugin(tauri_plugin_shell::init())
        .setup(|app| {
            // Development starts FastAPI from scripts/dev.py. Release builds ship
            // aegis-core as a Tauri sidecar so users never install Python.
            #[cfg(not(debug_assertions))]
            {
                let sidecar = app.shell().sidecar("aegis-core")?;
                let (_rx, child) = sidecar.spawn()?;
                app.manage(BackendChild(Mutex::new(Some(child))));
            }

            let open = MenuItem::with_id(app, "open", "Open AEGIS", true, None::<&str>)?;
            let scan = MenuItem::with_id(app, "scan", "Scan now", true, None::<&str>)?;
            let pause = MenuItem::with_id(app, "pause", "Pause monitoring", true, None::<&str>)?;
            let quit = MenuItem::with_id(app, "quit", "Exit", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&open, &scan, &pause, &quit])?;
            let _tray = TrayIconBuilder::new().menu(&menu).on_menu_event(|app, event| {
                match event.id().as_ref() {
                    "open" => { if let Some(w)=app.get_webview_window("main") { let _=w.show(); let _=w.set_focus(); } },
                    "quit" => app.exit(0),
                    action => { if let Some(w)=app.get_webview_window("main") { let _=w.emit("tray-action", action); } }
                }
            }).build(app)?;
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building AEGIS");

    app.run(|app_handle, event| {
        if matches!(event, RunEvent::Exit | RunEvent::ExitRequested { .. }) {
            #[cfg(not(debug_assertions))]
            if let Some(state) = app_handle.try_state::<BackendChild>() {
                if let Ok(mut guard) = state.0.lock() {
                    if let Some(child) = guard.take() { let _ = child.kill(); }
                    *guard = None;
                }
            }
        }
    });
}
