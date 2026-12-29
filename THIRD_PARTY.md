# Third-party software and art

Nothing third-party is bundled as code. The runtime (`dist/cbe.js`) and the CLI have no dependencies.

| Item | Licence | How it is used |
| --- | --- | --- |
| [Blender](https://www.blender.org) 4.5 LTS | GPL-3.0-or-later | A separate program, installed by the user, started by `scripts/cbe.cjs`. Its licence does not cover the pictures it renders. |
| [MPFB](https://extensions.blender.org/add-ons/mpfb/) 2.0.18 | Code GPL-3.0-or-later; base mesh, targets and rigs CC0-1.0 | A separate Blender extension, installed by the user. Our scripts in `blender/` call it. The rendered characters derive from its CC0 assets only. |

The scripts in `blender/` are original and MIT-licensed. Poses, animation, costumes and characters are original. No model, motion or texture from a hosted service (Mixamo, for example) is included.
