## See {#see}

```sh
cargo run -- --shot target/app.png --size 1000x800
cargo run -- --dump --shot target/app.png
```

## Act {#act}

```sh
cargo run -- --script tests/smoke.uis   # a script
cargo run -- --agent-json               # JSON-RPC over standard input and output
cargo run -- --agent-mcp                # the same as an MCP server
```

## Check {#check}

```uis
click "Save"
expect text:"Saved" exists
expect button:"Save" disabled
expect_nowarn
```

```sh
cargo jflib test   # exit code 0: every expectation was met
```

## Off by default {#off}

```rust
// nothing listens until the app is started with --agent, or the app's own setting says so
ui.set_agent_enabled(self.settings.get(&AGENTS));
```

```permissions
# PERMISSIONS: what an agent may do
agent.confirm document.save      # only with the user's OK
agent.deny    document.delete    # never
```
