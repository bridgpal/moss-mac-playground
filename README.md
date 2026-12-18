# MOSS Mac Playground

A prompt box and a Generate button for running quantized MOSS-Image-SFT locally on an Apple Silicon Mac. Designed around a working **16 GB M4 Mac mini** setup; M5 compatibility is expected but has not been separately tested.

![MOSS Playground interface while generating an image](assets/playground.png)

## Give this to your agent

> Set up https://github.com/bridgpal/moss-mac-playground on this Mac. Read README.md and AGENTS.md. Run the installer, start the playground, and verify a generated image using the neutral example prompt. Keep the built-in defaults. Tell me where images are saved and how to restart it.

## Start

Download this repository's ZIP from **Code → Download ZIP** and unzip it. In Terminal, enter its folder and run:

```sh
bash setup.sh
bash Start.command
```

After setup, you can double-click **Start.command**. It opens <http://127.0.0.1:8188>. Enter a description and click **Generate image**. Images and reproducible workflow JSON files are saved in `outputs/`. Double-click **Stop.command** (or run `bash Stop.command`) to stop both servers. Ctrl+C in the launch terminal also works. Stopping during generation cancels the current image. Restart with the same launcher.

First setup requires internet access and at least 25 GiB free disk. The installer downloads a managed Python 3.12 through uv, the pinned ComfyUI and MOSS sources, Python dependencies, and approximately 16.4 GB of model weights. No Homebrew, Node, Docker, Git, account, or API key is required. macOS may request permission to run a downloaded launcher; running `bash Start.command` from Terminal is also supported.

Everything installed by this project lives inside this folder: `.runtime/` holds uv, managed Python, download cache, sources and models; `.venv/` holds Python packages; `outputs/` holds your images. Stop the app before removing the folder. If you move it, recreate `.venv/` by rerunning setup because virtual environments contain absolute paths.

The interface itself uses Python's standard library and plain HTML. Model inference still requires PyTorch and ComfyUI's dependencies. Everything binds to loopback on this Mac; no cloud inference is used. After initial downloads, generation uses local files. Prompts and images remain on disk until you delete them.

## Defaults

| Setting | Value |
|---|---|
| Image | 832 × 576, one at a time |
| Steps | 20 |
| Sampler / scheduler | Euler / sgm_uniform |
| CFG / shift | 3 / 5 |
| Unconditional skip | Single layer 22 |
| Seed | Random each generation |
| Negative prompt | Empty |
| Text encoder | CPU, W4A8 GPTQ |
| Diffusion | Metal, INT8 ConvRot |
| VAE | Metal, FP32 decode |

These are practical defaults from the original local experiments, not a guarantee of perfect results for every prompt. Expect several minutes per image; the original 16 GB M4 runs at this size took roughly seven minutes. Close memory-heavy applications. More detailed prompts usually work better than single words.

Example: **A small red fox in a peaceful Japanese garden, autumn maple leaves, a wooden bridge and pond, soft morning light, watercolor illustration.**

## Validation

On the original 16 GB M4 Mac mini, the playground generated the neutral fox/garden prompt at 832×576 in approximately 407 seconds, saved a PNG plus workflow JSON, and displayed the result in the browser. Start and Stop were also checked, including shutdown of both servers. The two unit tests cover successful output saving and recovery from a backend error (`python -m unittest -v`). This test reused the existing model installation; a complete fresh-machine download and installation, and M5 hardware, remain unverified.

## Troubleshooting

- **Installation interrupted:** rerun `bash setup.sh`. Completed model files are checksum-verified and reused; incomplete files restart downloading.
- **Port already in use:** close the previous playground terminal or the program using ports 8188/8190. The launcher does not kill unrelated processes.
- **Model error or memory pressure:** inspect the terminal, close other heavy apps, and restart. The backend queue and errors are printed there.
- **Slow first generation:** model loading and text encoding take time before sampling begins.
- **Dependencies fail to install:** retain the error and report your macOS/chip details. The dependency snapshot comes from the working Mac; fresh installation on every macOS version has not been certified.

## Sources and reproducibility

The exact bundle used by this project is [nif0/MOSS-Image-SFT-ComfyUI](https://huggingface.co/nif0/MOSS-Image-SFT-ComfyUI), revision `61af6917a6c23f513b0cb8167db6ca5b652263ca`. The installer checks SHA-256 for all three files. It uses [MOSS-Image](https://github.com/OpenMOSS/MOSS-Image) commit `6be4453024c5acae9dcd0a191e26ee524e743310` and [ComfyUI](https://github.com/Comfy-Org/ComfyUI) commit `5071348042489b20e1a9b64cc178357df67ad08b`. `requirements.lock` records the local Python package versions. Source archives are downloaded directly, so Git is optional.

This repository contains only the launcher, installer, UI and workflow configuration. Upstream code and model weights are downloaded separately and retain their own licenses. The model bundle identifies its license as Apache-2.0; consult the upstream projects for their terms. This is an independent community wrapper, not an official OpenMOSS release.
