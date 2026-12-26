# Stand-in console

grandMA3 turns the OSC that Lux sends into DMX by itself. Beam and Blender DMX
only take DMX, and Lux has no Art-Net or sACN output of its own yet, so this
small program does that job. It answers to the same OSC addresses as the
[grandMA3 stage](../grandma3/README.md#drive-it-from-lux), plays the same six
looks and uses the same patch, so one Lux show drives every visualizer.

```
pip install -r ../grandma3/requirements.txt
python lux_console.py --sacn 127.0.0.1 --ponk 127.0.0.1    # Beam
python lux_console.py --sacn 127.0.0.1                     # Blender DMX
python lux_console.py --look 3 --level 200                 # start in a look
```

`--ponk` also sends the lasers as real point streams, which DMX can't carry.
It listens on port 8000 of this PC only. Close grandMA3 and Phosphor first:
they use the same port.

Keep the looks and levels in step with `../grandma3/plugin/LuxStage.lua`.
