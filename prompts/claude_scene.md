# 3. Your own story with Claude

`render.py` is a complete working scene (the flooding room). The fastest way to a new video is to let Claude rewrite it for your story. Open this folder in Claude Code (or attach `render.py`, `script.json` and your poses in a chat) and paste:

```
This folder is an animated-short kit. render.py draws a whole vertical 9:16 scene in Python with Pillow: background, effects, camera moves, overlays, word-by-word subtitles and sound effects. The character is a set of cut-out poses in cut/ (letters A, B, C...). Timings come from vo/lines.json and vo/words.json, and wt(i, 'word') returns the moment a word is spoken.

My new story:
[paste your script, one line per voiceover line]

My poses:
[A = standing, B = ..., C = ...]

Please:
1. Rewrite script.json for this story: scene name, tts text, subtitle text, pause after each line.
2. Rewrite render.py for the new setting. Keep the engine (Track, camera, pose crossfade, subtitles, grain, vignette, audio mixer) and replace the room-specific parts: build_wall, draw_water, the overlays and the SCENE PLAN block.
3. Every line should have something moving on screen: camera push-in, a pose change, an overlay popping in on the spoken word, or a sound effect.
4. After each change, run `python render.py --qa` on 4 to 6 moments and look at the frames before doing a full render.
```

Rules of thumb that made the example work
- The camera never stands still: every line has a slow push-in or a pan.
- Big text pops in on the exact word (`wt(i, 'word')`), not at the start of the line.
- A pose change is a hard cut when the character moves to a new spot, and a short crossfade only when they stay in place.
- First second = the hook. Put the biggest number or the strangest image on frame one.
- Check frames with `--qa` before every full render: a full render takes minutes, a QA frame takes seconds.
