## Hot reload {#hot-reload}

```sh
# each save builds the app again and brings it back where it was
cargo jflib watch
```

## Live inspector {#inspector}

```sh
cargo run -- --inspect        # Ctrl+Shift+I or F12 opens and closes it
```

```rust
// or from code, for a debug menu
ui.inspect_enable(true); // the keys work
ui.inspect_show(true);
```

## .uis test scripts {#uis}

```uis
# tests/smoke.uis
click "Click me"
click "Click me"
expect text:"Clicks: 2" exists
key ctrl+s
expect button:"Reset" enabled
shot target/smoke.png
```

```sh
cargo jflib test
```

## Screenshots without a window {#screenshots}

```sh
cargo run -- --shot target/app.png --size 1000x800 --theme dark
```

## Widget dumps {#dumps}

```sh
# the widgets as JSON lines: kind, id, label, rectangle, state
cargo run -- --dump --shot target/app.png
```

## New app in one command {#new-app}

```sh
cargo install cargo-jflib
cargo jflib new hello
cd hello
cargo run
```

## Build Manager {#build-manager}

```sh
git clone https://github.com/JFLibrary/JFLib
cd JFLib/apps/buildManager
cargo run
```
