-- Lux test stage setup for grandMA3 2.4 or newer.
--
-- Run it once, in the show that holds the imported stage:
--   Plugin "LuxStage"           groups, sequences, executors and the OSC input
--   Plugin "LuxStage" "video"   put the two video loops on the cubes and LED wall
--   Plugin "LuxStage" "check"   only report what is and isn't there
--
-- It creates objects numbered 101 and up on page 1 and refuses to touch any
-- slot that already holds something of yours.

local PAGE = 1
local OSC_NAME = "Lux"
local OSC_PORT = 8000

local GROUPS = {
  { 101, "Lux Spots", "Fixture 101 Thru 112" },
  { 102, "Lux Spots Up", "Fixture 101 Thru 108" },
  { 103, "Lux Spots Floor", "Fixture 109 Thru 112" },
  { 104, "Lux Washes", "Fixture 201 Thru 208" },
  { 105, "Lux Strobes", "Fixture 301 Thru 304" },
  { 106, "Lux Laser Outline", "Fixture 401" },
  { 107, "Lux Laser Shapes", "Fixture 402" },
  { 108, "Lux Lasers FOH", "Fixture 401 Thru 402" },
  { 109, "Lux Lasers Air", "Fixture 403 Thru 408" },
  { 110, "Lux LED Left", "Fixture 501 Thru 508" },
  { 111, "Lux LED Right", "Fixture 509 Thru 516" },
  { 112, "Lux LED", "Fixture 501 Thru 516" },
  { 113, "Lux Projectors", "Fixture 601 Thru 602" },
  { 114, "Lux Booth", "Fixture 701" },
  { 115, "Lux Cube Edges", "Fixture 801 Thru 861" },
}

-- One fader per part of the rig: { sequence, executor, name, group }
local LEVELS = {
  { 101, 201, "Lux Level Projection", 113 },
  { 102, 202, "Lux Level LED", 112 },
  { 103, 203, "Lux Level Lasers FOH", 108 },
  { 104, 204, "Lux Level Lasers Air", 109 },
  { 105, 205, "Lux Level Spots", 101 },
  { 106, 206, "Lux Level Washes", 104 },
  { 107, 207, "Lux Level Strobes", 105 },
  { 108, 208, "Lux Level Booth", 114 },
  { 109, 209, "Lux Level Cube Edges", 115 },
}

local COLOURS = {
  white = { 100, 100, 100 }, ice = { 45, 75, 100 }, blue = { 0, 12, 100 }, cyan = { 0, 90, 100 },
  green = { 0, 100, 25 }, magenta = { 100, 0, 70 }, violet = { 45, 0, 100 }, red = { 100, 0, 0 },
  ember = { 100, 28, 0 }, amber = { 100, 60, 8 },
}

-- Order matches the gobo wheels in the GDTF files.
local LASER_SHAPES = {
  "Dot", "Line H", "Line V", "Cross", "Circle", "Triangle", "Square", "Hexagon",
  "Star", "Cube", "Grid", "Beams", "Wave", "Lissajous", "Spiral", "Set Outline",
}
local SPOT_SHAPES = { "Open", "Circle", "Triangle", "Beams", "Grid", "Star", "Lissajous", "Spiral" }

-- A look sets colour, shape and position but never level, so the faders stay
-- in charge. Pan/tilt pairs spread across the group, in percent (50 = centre).
-- outline / shapes: { colour, laser shape, zoom %, spin % (50 = still) }
-- air: { colour, roll from, roll to, tilt from, tilt to } across the fans
local LOOKS = {
  { name = "Lux Look Outline", projector = "white", led = "ice", wash = "blue", booth = "ice", edges = "ice",
    spots = { "ice", "Open", 20 }, pan = { 50, 50 }, tilt = { 42, 42 },
    outline = { "white" }, shapes = { "cyan", "Cube", 25, 54 }, air = { "white", 50, 50, 50, 50 } },
  { name = "Lux Look Nebula", projector = "white", led = "violet", wash = "violet", booth = "cyan", edges = "magenta",
    spots = { "blue", "Spiral", 70 }, pan = { 42, 58 }, tilt = { 45, 45 },
    outline = { "cyan" }, shapes = { "magenta", "Lissajous", 45, 56 }, air = { "blue", 35, 65, 45, 55 } },
  { name = "Lux Look Ember", projector = "amber", led = "ember", wash = "ember", booth = "amber", edges = "amber",
    spots = { "ember", "Grid", 60 }, pan = { 40, 60 }, tilt = { 40, 40 },
    outline = { "ember" }, shapes = { "amber", "Grid", 60, 50 }, air = { "ember", 50, 50, 35, 65 } },
  { name = "Lux Look Vector", projector = "ice", led = "green", wash = "cyan", booth = "green", edges = "green",
    spots = { "cyan", "Triangle", 25 }, pan = { 35, 65 }, tilt = { 55, 55 },
    outline = { "green" }, shapes = { "cyan", "Triangle", 40, 62 }, air = { "green", 20, 80, 50, 50 } },
  { name = "Lux Look Machine", projector = "white", led = "white", wash = "white", booth = "white", edges = "white",
    spots = { "white", "Beams", 30 }, pan = { 50, 50 }, tilt = { 35, 65 },
    outline = { "white" }, shapes = { "white", "Square", 30, 50 }, air = { "white", 50, 50, 60, 60 } },
  { name = "Lux Look Redline", projector = "red", led = "red", wash = "red", booth = "red", edges = "red",
    spots = { "red", "Open", 5 }, pan = { 30, 70 }, tilt = { 60, 60 },
    outline = { "red" }, shapes = { "red", "Wave", 60, 50 }, air = { "red", 0, 100, 50, 50 } },
}
local LOOK_SEQUENCE, LOOK_EXECUTOR = 111, 301

-- Video loops: { file, appearance, start of the names of the surfaces it goes on }
local VIDEOS = {
  { "lux-projection-loop.webm", "Lux Projection", "set " },
  { "lux-ledwall-loop.webm", "Lux LED Wall", "led wall" },
}

local problems = 0

local function say(text, ...)
  Printf("LuxStage: " .. string.format(text, ...))
end

local function problem(text, ...)
  problems = problems + 1
  ErrPrintf("LuxStage: " .. string.format(text, ...))
end

local function run(command)
  local result = Cmd(command)
  if result ~= nil and result ~= "OK" and result ~= "Ok" then
    problem("%s -> %s", command, tostring(result))
  end
end

local function fixture(fid)
  return ObjectList("Fixture " .. fid)[1]
end

local function pool(name)
  return DataPool()[name]
end

local function executor(number)
  -- One executor at a time: ObjectList hangs onPC 2.5.1 on executor ranges.
  local ok, found = pcall(ObjectList, string.format("Page %d.%d", PAGE, number))
  local slot = ok and found and found[1]
  return slot and slot.Object or nil
end

-- Percent that lands in the middle of a wheel slot's DMX range.
local function shape_percent(shapes, wanted)
  local step = 256 // #shapes
  for i, name in ipairs(shapes) do
    if name == wanted then
      return ((i - 1) * step + step / 2) / 255 * 100
    end
  end
  error("no shape called " .. tostring(wanted))
end

local function select_group(number)
  run("ClearSelection")
  run("Group " .. number)
end

local function set(attribute, from, to)
  if to and to ~= from then
    run(string.format('Attribute "%s" At Absolute Percent %.2f Thru %.2f', attribute, from, to))
  else
    run(string.format('Attribute "%s" At Absolute Percent %.2f', attribute, from))
  end
end

local function colour(name)
  local c = COLOURS[name]
  set("ColorRGB_R", c[1])
  set("ColorRGB_G", c[2])
  set("ColorRGB_B", c[3])
end

local function store(sequence, name)
  run(string.format("Store Sequence %d Cue 1 /Overwrite /NoConfirmation", sequence))
  run(string.format('Label Sequence %d "%s"', sequence, name))
  run("ClearAll")
end

local function assign(sequence, number)
  run(string.format("Assign Sequence %d At Page %d.%d", sequence, PAGE, number))
end

local function laser(group, look)
  select_group(group)
  colour(look[1])
  if look[2] then
    set("Gobo1", shape_percent(LASER_SHAPES, look[2]))
    set("Zoom", look[3])
    set("Gobo1PosRotate", look[4])
  end
end

local function build_look(index, look)
  run("ClearAll")
  for group, name in pairs({ [113] = look.projector, [112] = look.led, [104] = look.wash, [114] = look.booth, [115] = look.edges }) do
    select_group(group)
    colour(name)
  end
  select_group(101)
  colour(look.spots[1])
  set("Gobo1", shape_percent(SPOT_SHAPES, look.spots[2]))
  set("Zoom", look.spots[3])
  set("Pan", look.pan[1], look.pan[2])
  set("Tilt", look.tilt[1], look.tilt[2])
  -- The outline laser always draws the set. Its art fits a 45 degree zoom.
  laser(106, look.outline)
  set("Gobo1", shape_percent(LASER_SHAPES, "Set Outline"))
  set("Zoom", (45 - 1) / (60 - 1) * 100)
  laser(107, look.shapes)
  select_group(109)
  colour(look.air[1])
  set("Pan", look.air[2], look.air[3])
  set("Tilt", look.air[4], look.air[5])
  local sequence = LOOK_SEQUENCE + index - 1
  store(sequence, look.name)
  assign(sequence, LOOK_EXECUTOR + index - 1)
end

-- Slots we are about to write, with the names that mean "ours".
local function conflicts()
  local found = {}
  local function look_at(kind, number, name)
    local object = pool(kind)[number]
    if object and object.name ~= name then
      found[#found + 1] = string.format("%s %d is '%s'", kind, number, tostring(object.name))
    end
  end
  local function look_at_executor(number, name)
    local object = executor(number)
    if object and object.name ~= name then
      found[#found + 1] = string.format("Page %d.%d holds '%s'", PAGE, number, tostring(object.name))
    end
  end
  for _, g in ipairs(GROUPS) do look_at("Groups", g[1], g[2]) end
  for _, l in ipairs(LEVELS) do
    look_at("Sequences", l[1], l[3])
    look_at_executor(l[2], l[3])
  end
  for i, look in ipairs(LOOKS) do
    look_at("Sequences", LOOK_SEQUENCE + i - 1, look.name)
    look_at_executor(LOOK_EXECUTOR + i - 1, look.name)
  end
  return found
end

-- Playback over OSC only. Receive Command stays off: grandMA3 listens on every
-- network interface, so turning it on would let anyone on the LAN run commands.
local function setup_osc()
  local base = ShowData().OSCBase
  local line
  for _, child in ipairs(base:Children()) do
    if child.name == OSC_NAME then
      line = child
    elseif tonumber(child:Get("Port", Enums.Roles.Display)) == OSC_PORT then
      say("OSC line '%s' already uses port %d; check that both should listen", tostring(child.name), OSC_PORT)
    end
  end
  if not line then
    line = base:Append()
    line:Set("Name", OSC_NAME)
  end
  local wanted = {
    { "Mode", "UDP" }, { "Port", tostring(OSC_PORT) }, { "Prefix", "" }, { "FaderRange", "255" },
    { "Receive", "Yes" }, { "ReceiveCommand", "No" }, { "Send", "No" }, { "SendCommand", "No" },
  }
  for _, pair in ipairs(wanted) do line:Set(pair[1], pair[2]) end
  -- A port change only takes effect when the input is switched off and on.
  base:Set("EnableInput", "No")
  coroutine.yield(0.2)
  base:Set("EnableInput", "Yes")
  for _, pair in ipairs(wanted) do
    local got = tostring(line:Get(pair[1], Enums.Roles.Display) or "")
    if got ~= pair[2] and tonumber(got) ~= tonumber(pair[2]) then
      problem("OSC %s is '%s', expected '%s'", pair[1], got, pair[2])
    end
  end
end

local function check()
  local missing = {}
  local function need(ok, what) if not ok then missing[#missing + 1] = what end end
  for _, fid in ipairs({ 101, 112, 201, 208, 301, 304, 401, 408, 501, 516, 601, 602, 701, 801, 861 }) do
    need(fixture(fid), "Fixture " .. fid)
  end
  for _, g in ipairs(GROUPS) do need(pool("Groups")[g[1]], "Group " .. g[1]) end
  for _, l in ipairs(LEVELS) do
    need(pool("Sequences")[l[1]], "Sequence " .. l[1])
    need(executor(l[2]), string.format("Page %d.%d", PAGE, l[2]))
  end
  for i = 1, #LOOKS do
    need(pool("Sequences")[LOOK_SEQUENCE + i - 1], "Sequence " .. LOOK_SEQUENCE + i - 1)
    need(executor(LOOK_EXECUTOR + i - 1), string.format("Page %d.%d", PAGE, LOOK_EXECUTOR + i - 1))
  end
  if #missing == 0 then
    say("check passed: fixtures, groups, sequences and executors are all there")
  else
    problem("missing: %s", table.concat(missing, ", "))
  end
end

-- A property as the console shows it, or "" if it can't be read.
local function shown(object, property)
  local ok, value = pcall(function() return object:Get(property, Enums.Roles.Display) end)
  return ok and value ~= nil and tostring(value) or ""
end

-- Names of an object's properties that contain every given word.
local function properties(object, ...)
  local found = {}
  for i = 0, object:PropertyCount() - 1 do
    local name = object:PropertyName(i)
    local hit = true
    for _, word in ipairs({ ... }) do hit = hit and name:lower():find(word, 1, true) ~= nil end
    if hit then found[#found + 1] = name end
  end
  return found
end

local function number_of(object)
  return tonumber(object.no) or tonumber(shown(object, "No"):match("%d+"))
end

local function free_number(objects)
  local used = {}
  for _, object in ipairs(objects:Children()) do used[number_of(object) or 0] = true end
  local n = 901
  while used[n] do n = n + 1 end
  return n
end

local function find_video(videos, file)
  local stem = file:gsub("%.%w+$", "")
  for _, video in ipairs(videos:Children()) do
    local text = (tostring(video.name) .. " " .. shown(video, "FileName")):lower()
    if text:find(stem, 1, true) then return video end
  end
end

local function find_named(objects, name)
  for _, object in ipairs(objects:Children()) do
    if object.name == name then return object end
  end
end

-- Scene objects are found by name, because grandMA3 may import them without an
-- ID. Their children are searched too: the import can group them.
local function find_surfaces(start)
  local found = {}
  local function walk(parent)
    for _, object in ipairs(parent:Children()) do
      local name = tostring(object.name):lower():gsub("_", " ")
      if name:sub(1, #start) == start then
        found[#found + 1] = object
      else
        walk(object)
      end
    end
  end
  for _, stage in ipairs(Patch().Stages:Children()) do walk(stage.Fixtures) end
  return found
end

local function link_video(appearance, video)
  run(string.format("Assign Video %d At Appearance %d", number_of(video), number_of(appearance)))
  local seen = {}
  for _, property in ipairs(properties(appearance, "image")) do
    local value = shown(appearance, property)
    seen[#seen + 1] = property .. "=" .. value
    if value ~= "" and value:find(tostring(video.name), 1, true) then return true end
  end
  problem("couldn't confirm that '%s' uses the video. It has: %s", tostring(appearance.name), table.concat(seen, ", "))
end

local function put_video(file, name, start)
  local surfaces = find_surfaces(start)
  if #surfaces == 0 then
    return problem("no surface called '%s...' in the patch. Was Scene Objects ticked in the MVR import?", start)
  end
  local videos = ShowData().MediaPools.Videos
  local video = find_video(videos, file)
  if not video then
    run(string.format('Import Video %d /File "%s"', free_number(videos), file))
    coroutine.yield(0.5)
    video = find_video(videos, file)
  end
  if not video then
    return problem("%s didn't import. Edit an empty slot in the Videos pool, tap Import, pick the file, "
      .. "then run this again.", file)
  end
  say("%s is Video %d", file, number_of(video))

  local pool_of = ShowData().Appearances or DataPool().Appearances
  local appearance = find_named(pool_of, name)
  if not appearance then
    local number = free_number(pool_of)
    run(string.format("Store Appearance %d /NoConfirmation", number))
    run(string.format('Label Appearance %d "%s"', number, name))
    appearance = find_named(pool_of, name)
  end
  if not appearance then return problem("couldn't make the appearance '%s'", name) end
  link_video(appearance, video)

  for _, surface in ipairs(surfaces) do
    local targets = properties(surface, "material", "over")
    if #targets == 0 then
      problem("'%s' has no Material Overwrite setting. Its material settings: %s", tostring(surface.name),
        table.concat(properties(surface, "material"), ", "))
    end
    for _, property in ipairs(targets) do
      surface:Set(property, appearance)
      local value = shown(surface, property)
      if value:find(name, 1, true) then
        say("%s: %s = %s", tostring(surface.name), property, value)
      else
        problem("%s: %s is '%s' after setting it", tostring(surface.name), property, value)
      end
    end
  end
end

local function setup_video()
  for _, v in ipairs(VIDEOS) do
    local ok, err = pcall(put_video, v[1], v[2], v[3])
    if not ok then problem("%s stopped: %s", v[2], tostring(err)) end
  end
  if problems == 0 then
    say("videos are on the cubes and the LED wall. Raise fader 201 to light the cubes.")
  else
    say("video setup finished with %d problem(s), listed above", problems)
  end
end

local function main(_, argument)
  problems = 0
  if argument == "check" then return check() end
  if argument == "video" then return setup_video() end
  if not (fixture(101) and fixture(516) and fixture(861)) then
    return problem("this version of the stage isn't in the show. Import lux-stage.mvr first (Show Creator > Partial Show Read > MVR).")
  end
  local taken = conflicts()
  if #taken > 0 then
    return problem("nothing changed, these slots are in use: %s. Use an empty show.", table.concat(taken, "; "))
  end

  run("ChangeDestination Root")
  run("ClearAll")
  for _, g in ipairs(GROUPS) do
    run("ClearSelection")
    run(g[3])
    run(string.format("Store Group %d /Overwrite /NoConfirmation", g[1]))
    run(string.format('Label Group %d "%s"', g[1], g[2]))
  end
  for _, l in ipairs(LEVELS) do
    run("ClearAll")
    run("Group " .. l[4])
    run("At 100")
    store(l[1], l[3])
    assign(l[1], l[2])
    -- A sequence starts itself only when its fader rises from zero, so faders
    -- have to start there for OSC levels to do anything.
    run(string.format("FaderMaster Sequence %d At 0", l[1]))
  end
  for i, look in ipairs(LOOKS) do build_look(i, look) end
  run("ClearAll")

  local ok, err = pcall(setup_osc)
  if not ok then problem("OSC setup failed: %s", tostring(err)) end
  check()
  if problems == 0 then
    say("ready. Faders 201-209 are levels (all at 0 now), keys 301-306 are looks. Save the show.")
  else
    say("finished with %d problem(s), listed above", problems)
  end
end

return main
