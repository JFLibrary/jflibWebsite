## Output streams {#streams}

```rust
use plat::audio::{Config, Stream};

// a callback fills the buffer: a 440 Hz tone
let cfg = Config { rate: 48_000, channels: 2, latency_ms: 30, name: "Tone" };
let mut t = 0u32;
let tone = Stream::open_fill(&cfg, move |buf| {
    for frame in buf.chunks_exact_mut(2) {
        let s = 0.1 * ((t * 440 * 2 / 48_000 % 2) as f32 * 2.0 - 1.0); // a square wave
        frame.fill(s);
        t = (t + 1) % 48_000;
    }
    true // false ends the stream
})?;
tone.set_volume(0.5);

// or write what a decoder gives
let mut out = Stream::open(&Config::new(44_100, 2))?;
let taken = out.write(&samples); // as much as fits
```

## Short sounds {#short-sounds}

```rust
use plat::audio::{self, Sound};

audio::play_file("app://click.wav")?; // WAV or Ogg Vorbis

let bell = Sound::load("app://bell.oga")?; // keep it, play it often
let voice = audio::play(&bell)?;           // sounds mix
voice.set_volume(0.3);
```

## System sounds {#system-sounds}

```rust
use plat::audio;

ui.beep(audio::SOUND_WARNING); // from the user's sound scheme

if ui.dialog_begin(ID_ASK, "Replace the file?", &open) {
    ui.dialog_sound(audio::SOUND_QUESTION); // once, as the dialog opens
    ui.dialog_buttons(Some("Replace"), None, Some("Cancel"));
}
ui.dialog_end();
```

## Microphone {#microphone}

```rust
use plat::audio::{Capture, CaptureConfig, CaptureState};

// PERMISSIONS has the line audio.input; the system asks the user
let mut mic = Capture::open(&CaptureConfig { voice: true, ..CaptureConfig::new(16_000, 1) })?;

let mut buf = [0.0f32; 1600];
let n = mic.read(&mut buf); // whole frames, 0: nothing yet
self.level = mic.level();   // for a meter, 0 to 1
if mic.state() == CaptureState::Denied {
    self.hint = "The microphone is not allowed.";
}
mic.pause(); // the device stands still, start() goes on
```

## Voice chat {#voice-chat}

```rust
use voice::{Chat, ChatConfig, Everyone, Relay, RelayConfig};

// a client: push to talk
let mut chat = Chat::new(ChatConfig::DEFAULT);
chat.connect(true); // true: the connection is encrypted
chat.talk(key_is_down);
chat.record(&microphone); // mono, at voice::RATE
while let Some(m) = chat.take_out() {
    if m.reliable { client.send_reliable(&m.data)?; } else { client.send(&m.data)?; }
}
chat.play(&mut loudspeakers); // left and right

// the server passes speech on, here to everyone in the room
let mut relay = Relay::new(RelayConfig::DEFAULT);
relay.join(conn, player, room, true);
relay.message(conn, &data, now_ns, &mut Everyone);
while let Some(m) = relay.take_out() {
    server.send(m.conn, &m.data)?;
}
```
