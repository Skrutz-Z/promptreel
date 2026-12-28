# Promptreel

A local studio for making AI videos from a text prompt. You bring your own API key for the video provider you want, and Promptreel gives you one interface for all of them: write the shot, pick a look and a camera move, choose the provider and model, and finished clips land in a reel on your own computer.

![Studio](docs/studio.png)

- **Bring any key.** Google Gemini (Omni Flash), Runway, Luma Dream Machine, Replicate and fal.ai. Replicate and fal can run *any* video model by its ID, so new models work without a code change.
- **Realistic or animated.** Style presets for cinematic, documentary, aerial drone and product shots, plus 2D anime-style, 3D animated film, stop-motion clay, watercolor and pixel art. Camera moves include push-in, pan, orbit, tracking and handheld. Every preset is plain descriptive language, with no studio or artist names, and the exact prompt sent is shown before you generate.
- **Image to video.** Models that take a start frame (Runway Gen-4 Turbo and Gen-4.5, many Replicate and fal models) show a drop zone for one.
- **Takes and remix.** Generate up to four takes at once (seeds step automatically), star the keepers, and remix any clip to load its prompt and settings back into the composer.
- **Your keys stay local.** Keys are saved in a SQLite file on your machine, shown masked, and sent only to the provider you pick. Environment variables and a `.env` file work too.
- **Free offline motion.** With no key at all, "Offline motion" renders an HD animated scene in your browser and records it as an MP4 (or WebM): 720p or 1080p, 30 fps, up to 10 seconds. The scene is built from words in the prompt (time of day, mountains, water, city, forest, desert, rain, snow, fog, lanterns, aurora, birds, or a product on a turntable) and follows the camera move and style. It's coded motion graphics, not a photoreal AI model.
- **No dependencies.** Python 3.10+ standard library only.

## Quick start

```bash
git clone https://github.com/Skrutz-Z/promptreel.git
cd promptreel
python -m pip install -e .        # optional; or use the start scripts below
promptreel serve                  # http://127.0.0.1:8770/
```

On Windows, double-click `start.bat`. It runs the server in the background with no console window and replaces any copy that's already running. On macOS or Linux, run `./start.sh`.

Open **API keys**, paste a key for the provider you use, press **Test**, then go back to **Studio** and generate.

From the command line:

```bash
promptreel generate "a paper boat sailing down a rain gutter, macro lens" --provider runway --model gen4.5 --style cinematic
```

## Providers

| Provider | Key from | Models included | Notes |
|---|---|---|---|
| Google Gemini | Google AI Studio | `gemini-omni-1.1-flash` | Interactions API. 720p, 1080p or 4K, 16:9 or 9:16, with audio. Needs a paid Gemini API plan. |
| Runway | Runway developer portal | `gen4.5`, `gen4_turbo` | Text or image to video, 5 or 10 seconds. |
| Luma | Luma Dream Machine API | `ray-2`, `ray-flash-2` | 5 or 9 seconds, up to 1080p. |
| Replicate | replicate.com account | `minimax/video-01` or any `owner/name` | Extra model inputs go in **More options → Advanced JSON**. |
| fal.ai | fal dashboard | Luma Ray 2, Kandinsky 5, or any fal model ID | Same Advanced JSON box for model-specific inputs. |
| Offline motion | none | motion scene | Rendered in your browser, 4 to 10 seconds, 720p or 1080p. Keep the page open while it records. |

Each adapter was written from the provider's API reference (December 2026) and is covered by tests against recorded request and response shapes. They have not been run against live accounts from this repository's CI, so if a provider changes its API, the error it returns is shown on the clip card.

Two well-known APIs are deliberately absent: OpenAI's Sora 2 Videos API was shut down on September 24, 2026, and the Veo 3.1 preview model IDs in the Gemini API were retired on October 22, 2026, in favor of Gemini Omni Flash. Veo 3.1 remains available on Google Cloud's Vertex AI, and through Replicate or fal if they host it.

## How it works

```
browser  ──►  local server (127.0.0.1, per-run token)
                 │  validates the request, builds the final prompt
                 ▼
             SQLite job queue  ◄──  background worker
                                     submit → poll every 5 s → download
                                     ▼
                              promptreel-data/library/<id>.mp4
```

- `providers/` holds one small adapter per provider behind a common `submit` / `poll` interface.
- `render_js.py` is the in-browser scene renderer for Offline motion. It draws each frame on a canvas, records it in real time with `MediaRecorder` and uploads the finished file to the local server. Blurs and soft light use cached sprites and low-resolution passes, so it holds 30 fps without a GPU.
- `worker.py` advances every job. A brief network failure while polling is retried for about a minute before the job fails; jobs time out after 30 minutes.
- `server.py` binds to localhost only, checks the Host header and a per-run token on every API call, and serves videos with byte-range support so the player can seek.
- Jobs still rendering when you stop the server resume the next time you start it.

Data lives in `./promptreel-data` (or `PROMPTREEL_HOME`): the database with your keys and job history, and the `library` folder with the videos. It is gitignored.

## Responsible use

Providers bill your account for every clip and apply their own content policies, which Promptreel passes through as errors. Promptreel also refuses prompts that combine minors with sexual content before anything is sent. Don't generate real people without their consent, and label AI-generated footage when you share it.

## Development

```bash
pip install pytest ruff
pytest -q
ruff check src tests
```

## License

MIT
