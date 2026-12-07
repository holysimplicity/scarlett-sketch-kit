# 1. Your character (Gemini)

Run this once in Gemini (image generation). Regenerate until you like the face. This image is your reference for every pose.

Fill in the brackets with your own character. Keep the style part and the last two sentences: the flat magenta background is what lets `prep.py` cut the character out cleanly.

```
Flat 2D vector cartoon character, full body, front view, standing straight, arms down. [WHO: age, gender, build], [HAIR: length, style, color], [FACE: eyes, expression], [CLOTHES: top, bottom, shoes, with colors]. Simple clean shapes, soft subtle gradients on clothes, thin clean outlines, muted realistic colors, style of a modern minimalist animated explainer. Solid flat magenta background #FF00FF, no shadow on the floor, no other objects, no text. Vertical 9:16, character centered and fills 80% of the height.
```

Example of a filled-in line:

```
A man in his thirties, slim build, short messy black hair, tired brown eyes and a nervous half-smile, yellow raincoat over a grey t-shirt, dark green cargo pants, brown boots.
```

Tips
- Make the character yours: distinct hair and one bright clothing color make them recognizable in a feed.
- Avoid magenta, pink or purple on the character itself: those parts would turn transparent.
- No floor shadow: a shadow on magenta leaves a dark smudge after cutting.
