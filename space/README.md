---
title: MicroJudge
emoji: ⚖️
colorFrom: indigo
colorTo: gray
sdk: gradio
app_file: app.py
pinned: false
license: mit
short_description: Is an AI answer backed by its source document?
---

# MicroJudge demo

Checks whether a claim is supported by a source document, abstaining when unsure.
Fast mode: HHEM-2.1-Open with temperature scaling and a dev-fitted abstention policy.
Hardware: ZeroGPU (free tier). The project itself targets CPU (3.3 s per ~800-word request on 2 CPU threads).

Code, experiments and limitations: https://github.com/CyrusNamjoo/microjudge
