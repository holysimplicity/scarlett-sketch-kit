# Scarlett Sketch Kit

Animated vertical shorts where **every frame is drawn in code**. No animator, no After Effects, no video model, no drawing skills.

The example is an 87-second survival puzzle: a room that floods every night, rising water, a timer, item slots, word-by-word subtitles and sound effects. All of it is one Python script. The only images are character poses from Gemini.

Made by [@holy_simplicity](https://x.com/holy_simplicity) with Claude. If the kit helped you, a follow on X means more kits like this.

```
script.json  ->  voice.py  ->  prep.py  ->  render.py  ->  out/final.mp4
 (your story)    (ElevenLabs)  (cut poses,   (scene, camera,
                               word timings)  subtitles, sound)
```

## What you need

| Tool | Cost | What for |
|---|---|---|
| Python 3.10+ | free | runs the scripts |
| ffmpeg | free | audio and the final mp4 |
| Gemini | free | character poses |
| ElevenLabs | free plan (10k characters/month) | the voice |
| Claude | your subscription | adapting the scene to your own story |

Tested on Windows. Mac and Linux work too; see "Fonts" below.

## Step 1. Install

```
pip install -r requirements.txt
```

ffmpeg: Windows `winget install Gyan.FFmpeg`, Mac `brew install ffmpeg`, Linux `sudo apt install ffmpeg`.

## Step 2. Character and poses

1. Make the character with the prompt in `prompts/gemini_character.md`.
2. Make the poses with `prompts/gemini_poses.md`, attaching the character image every time.
3. Put the images into `poses/` and list them in `script.json` under `"poses"`.

The background must be flat magenta `#FF00FF`: that is how `prep.py` cuts the character out.

## Step 3. Voice

1. Sign up at elevenlabs.io. Profile -> API Keys -> create a key with Text to Speech access.
2. Put the key into an environment variable (never into a file you share):
   - Windows PowerShell: `setx ELEVENLABS_API_KEY "your-key"` and open a new window
   - Mac/Linux: `export ELEVENLABS_API_KEY="your-key"`
3. Pick a voice in the ElevenLabs Voice Library, copy its voice ID into `script.json` (`"voice_id"`). The example uses Laura.
4. Run:

```
python voice.py
```

Every line becomes its own mp3 in `vo/`. To redo one line, delete its mp3 and run again: only that line is generated.

Free plan note: ElevenLabs requires you to credit them on the free plan and does not allow commercial use. Put "Voice: ElevenLabs" in your video description, and upgrade before you monetize.

## Step 4. Cut poses and time the words

```
python prep.py
```

This writes transparent poses to `cut/` and the timing of every spoken word to `vo/words.json` (Whisper runs locally; the first run downloads the model, about 500 MB).

## Step 5. Render

Check single frames first (seconds each):

```
python render.py --qa 1,10,30,60
```

Then the full video (about 30 minutes for the 87-second example on a laptop):

```
python render.py
```

The result is `out/final.mp4`: 1080x1920, 30 fps, loudness set for phones.

## Your own story

`render.py` draws the flooding room. For a different story, give Claude the prompt in `prompts/claude_scene.md`: it rewrites `script.json` and the scene part of `render.py` and keeps the engine (camera, poses, subtitles, sound).

## Fonts

On Windows the built-in Bahnschrift and Ink Free are used. On Mac/Linux download **Oswald** and **Caveat** from fonts.google.com (free) and put the .ttf files into `fonts/`.

## Files

```
script.json            the story: voice lines, subtitles, pauses, poses
voice.py               ElevenLabs voice, one mp3 per line
prep.py                cuts poses out of magenta, Whisper word timings
render.py              the scene and the final video
prompts/               Gemini prompts (character, poses) and the Claude prompt
poses/                 your Gemini images go here
fonts/                 optional fonts for Mac/Linux
```

Free to use for your own videos.
