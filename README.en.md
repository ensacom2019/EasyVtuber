# EasyVtuber

[한국어](README.md) | **English**

EasyVtuber is a local tool that prepares character images for Live2D production, with assets for Cubism and browser-based previews.

It creates part images, layered PSDs, layer manifests, rigging references, and review previews from character artwork, reference images, and intermediate assets. It prepares the materials needed before editing ArtMeshes and Deformers in Cubism; it does not automatically produce a finished Live2D model.

## Preview

### Character selector and PSDs

The repository includes **Osage Sickly Girl, SD Girl (Teal Coral), Fox Mage, and Varsity Bob** test PSDs and a browser rig tester. From the repository root, run:

```powershell
python -m http.server 8025 --bind 127.0.0.1
```

Open the [local test page](http://127.0.0.1:8025/test/), select a character, then test blinking, mouth opening, and head rotation. No npm build is needed.

PSDs: [Osage Sickly Girl](test/models/osage_sickly_girl.psd) · [SD Girl](test/models/teal_coral_chibi.psd) · [Fox Mage](test/models/fox_mage.psd) · [Varsity Bob](test/models/varsity_bob.psd).

These are review samples, not finished Cubism rigs. Varsity Bob is an archived candidate with combined eyes and does not support gaze movement. Chisa is excluded from the current test distribution. See the [test guide](test/README.md) for provenance and limitations. These four PSDs are explicit exceptions to the default exclusion of private/generated artwork.

### Animated Demo

![EasyVtuber animated demo](assets/easyvtuber-demo.gif)

### Parts and Assembly Preview

![EasyVtuber parts and assembly preview](docs/images/reference_first_assembly_overview.png)

## Features

- Create character workspaces and output directories
- Generate candidate parts, layer images, and manifests from source artwork
- Build PSD packages for Live2D Cubism
- Generate compatible PSDs and HTML previews for Anime2.5DRig
- Preview individual face, hair, clothing, and accessory parts
- Create composite previews, difference images, and contact sheets for review
- Prepare file structures and checklists for VTube Studio delivery

## Inputs and Outputs

Keep input materials in your local workspace:

- Original character artwork
- Reference images
- A character project specification in JSON
- PSDs, PNGs, and manual review materials as needed

Main outputs are generated under `outputs/`:

- PSDs for Cubism import
- HTML rigging previews
- Anime2.5DRig-compatible PSDs
- Individual part PNGs
- Layer mapping JSON files
- Review preview images
- Supporting documents for VTube Studio packaging

Source artwork, generated images, PSDs, ZIP archives, and generated browser previews are excluded from Git by default because of file size and rights considerations.

## Installation

### Repository production skill

[easyvtuber-production](.agents/skills/easyvtuber-production/SKILL.md) documents source-guided part production/review, PSD packaging, and gallery integration. Open this repository in Codex and invoke `$easyvtuber-production`; if your environment does not discover repository skills, reference its `SKILL.md` directly.

The skill includes an aligned PNG-to-PSD packager and behavioral tests. It requires Python 3.11+, Pillow, and psd-tools. Original references and intermediate generation assets remain separate inputs; a fresh clone does not reproduce all historical image generation.

```powershell
python .agents/skills/easyvtuber-production/scripts/package_psd.py path/to/package.json path/to/new-model.psd
python .agents/skills/easyvtuber-production/scripts/test_package_psd.py
```

See the [package contract](.agents/skills/easyvtuber-production/references/psd-package.md) before preparing a manifest.

### Python production tools

Python 3.11 or later is recommended.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Some scripts work with separate applications or runtimes:

- Live2D Cubism: open PSDs and edit ArtMeshes, Deformers, and parameters
- VTube Studio: check the finished model exported from Cubism
- Anime2.5DRig: preview 2.5D movement in a browser

## Quick Start

Once the project state and local inputs are prepared, run the validation script:

```powershell
python scripts/validate_project.py
```

Character-specific build scripts are in `scripts/`. For example, the Chisa scripts create a Cubism package, a browser preview, and motion previews:

```powershell
python scripts/build_chisa_cubism_package.py
python scripts/build_chisa_anime25d_preview.py
python scripts/generate_chisa_motion_previews.py
```

Serve the generated HTML preview locally:

```powershell
cd outputs/live2d/chisa_anime25d_preview
python -m http.server 8025 --bind 127.0.0.1
```

Open `http://127.0.0.1:8025/` in your browser to view the Anime2.5DRig preview.

## Directory Structure

```text
docs/          Program documentation and character project templates
scripts/       Part, PSD, preview, and validation scripts
tools/         External runtimes and local review tools
schemas/       Project specification and manifest schemas
workspace/     Local character project materials
outputs/       Generated PSDs, PNGs, HTML, JSON, and review images
references/    Reference materials
```

Production can create large image files in `workspace/` and `outputs/`. Keep working assets and generated results locally; the public repository contains code, documentation, templates, and selected demo media.

## Example Outputs

A character project typically produces files in these locations:

```text
outputs/live2d/<character>/active/anime25d/
outputs/live2d/<character>/active/cubism/
outputs/live2d/<character>/active/previews/
outputs/generated/<character>/
```

The Chisa examples use:

```text
outputs/live2d/chisa_cubism_import/
outputs/live2d/chisa_anime25d_preview/
outputs/generated/chisa/
```

## Current Status

EasyVtuber is a collection of automation tools for Live2D preparation and review. With the required local inputs and character setup, its scripts produce PSDs, part images, browser previews, and review reports before Cubism editing.

Final model quality depends on ArtMesh construction, Deformer setup, parameter keyforms, physics settings, and testing in VTube Studio.

## Projects and Acknowledgements

EasyVtuber uses the following external runtime and libraries in its code. Thank you to their creators and contributors.

| Project | Role in EasyVtuber |
| --- | --- |
| [Anime2.5DRig / 852wa](https://github.com/852wa/Anime2.5DRig) | External runtime for browser-based 2.5D previews and the target PSD layer format. |
| [anime-face-detector / hysts](https://github.com/hysts/anime-face-detector) | Dependency used to detect anime faces and landmark candidates. |
| [psd-tools](https://github.com/psd-tools/psd-tools) | Dependency for working with PSD files. |

Each project's code and assets remain subject to its own license and terms.
