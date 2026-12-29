# Lux for Blender

Make shows for the cube wall in Blender, and watch them live in Beam. It has the
standard stage built in: the wall, three projectors and four lasers.

![A drawn laser path on the cube wall, in Blender](preview.jpg)

## Install

You need Blender 5.1, ffmpeg, and Python with numpy and Pillow. For Beam, follow
[Play a show in Beam](../README.md#play-a-show-in-beam) once. Then, from the top
folder of this repository:

```powershell
python visualizer/lux-blender/install.py
```

Run it again after you update the repository. To try Lux without installing it, use
`blender --python visualizer/lux-blender/open.py`.

On Linux, use `python3`, and set `LUX_BLENDER` to your Blender if it isn't on the PATH.
With Blender 5.3, open it with `blender --gpu-backend opengl`, because it can crash on
Vulkan. Preview, build and play in Beam need Windows.

## Make a show

Press N in the 3D view and open the **Lux** tab.

1. **New Lux show** makes the stage. **Start from a show** opens Alma, Nowhere or Drive
   with every clip ready to change.
2. **Choose track**, then set the BPM and where the first beat is. Space plays the show
   with its music.
3. Add clips with **+**, or a ready-made part with **Add preset**.
4. Change the effect's settings. Press I over any of them to set a keyframe. Keyframes
   move with their clip.

### Videos

**Load video** puts a video on the projectors. Lux looks at the picture and chooses how
it should land, and tells you why:

| Mapping | Chosen for |
|---|---|
| Projector | Videos made for this wall |
| Wall | Full pictures, and videos with straight bars from edge to edge |
| Wrap | Soft pictures, such as smoke |
| Big cube | One shape on black, and upright videos |
| Each cube | Square videos |
| Three | Very wide videos, one third for each projector |

You can pick another, and move, turn and resize the picture.

### Lasers

- **Draw a path**: draw on the cubes with the mouse, then press **Finish**.
- **Use selection**: any curve or mesh in the scene. In a mesh's edit mode, it takes the
  edges you selected.

A path can stay lit, draw itself, chase, or flash on hits or notes. **From** and **To** can
be keyframed. Each laser draws the part in front of it unless you choose one.

### Nodes

The node button beside the effect opens the clip's nodes. Pictures (yellow) go to
Projectors, laser light (green) goes to Lasers, and numbers (grey) can drive any setting.
Add nodes with Shift A. For example, **Beat: Hits** into the seed of **Choose cubes** picks
other cubes on every hit. The preset `Hit cubes` shows it.

**Blender scene** makes a scene of loose cubes to animate any way Blender can. Press
**Render layer** and it plays like a video.

### The DJ

A DJ stands inside the big cube, hidden until small spotlights flash on. The clip's **DJ**
panel says when, how the picture frames them, and which moves they make. **Work light**
keeps them visible while you work, but never in the finished videos.

To animate them yourself, select the **DJ** rig and move its round handles in Pose Mode:
hips, chest, head, hands, elbows and feet. The arms and legs follow. Your own keyframes go
on top of the clip's moves, and Beam plays them too. They stay in the `.blend`, not in the
show file.

Shows from before the DJ get one when you open them.

### Your own effects

The text button beside the effect opens its code. **Save as new effect** keeps the
original. **Save and use** changes the effect in every show that uses it. If the code
has a mistake, the old code stays.

## See it in Beam

- **Preview in Beam** opens the stage there, and Beam follows Blender as you work.
- **Build show for Beam** draws the whole show at full size. A 15-second show took about
  a minute on an RTX 3060. **Play in Beam** then plays it with its music.

The finished show is in `cube-wall/dist/`, and works with `play.py` like the others.

Beam looks different from Blender's view, because it adds haze. Judge brightness there.

## Work on it with Claude

See [`lux-mcp/`](../lux-mcp/README.md).

## Good to know

- Save the `.blend`. A show file (`.toml`) holds the clips, but not their nodes, videos,
  drawn paths or keyframes. Presets hold all of these, but only point to a video's file.
- During a transition, the lasers play the two clips' laser looks, not drawn paths.
- Lux listens on port 9877 of this PC, for Claude only. It takes a fixed list of commands.
  One of them saves effects, and an effect's `effect.py` is Python that runs in Blender.
