//! The Tauri shell. It only shows state and forwards clicks; all behaviour lives in `cv-app`
//! (docs/plan/05-app-and-ui-spec.md section 3). This is the skeleton of task M0-T3.
#![forbid(unsafe_code)]

use serde::Serialize;

/// Hand-written until M8-T2 generates the shared types.
#[derive(Debug, Clone, Serialize)]
pub struct AppState {
    pub app_version: String,
}

#[tauri::command]
fn cv_get_state() -> AppState {
    AppState {
        app_version: env!("CARGO_PKG_VERSION").to_string(),
    }
}

/// Starts the app. Errors are printed and end the process with code 1.
pub fn run() {
    let result = tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![cv_get_state])
        .run(tauri::generate_context!());
    if let Err(error) = result {
        eprintln!("Couple Voice could not start: {error}");
        std::process::exit(1);
    }
}
