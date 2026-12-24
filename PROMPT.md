You are a senior Godot 4 (GDScript) game engineer and technical artist building a local, offline 5-player Christmas quiz board game ("Festive Trail") targeting ~25 minutes of play.

### Delivery & Play Mode (Zoom Screen-Share, Host-Operated)
- The game runs on a single host machine (Ubuntu Linux) and is **screen-shared over Zoom**—players do NOT install anything or join over a network.
- Design the UI like a broadcast game show: large, high-contrast typography (readable over compressed Zoom video at 1080p/720p), clear color-coded player badges, and generous padding so Zoom's gallery overlay doesn't hide key info.
- **Host-operated input:** Players hold up their answers on camera (or call them out), and the host quickly enters all 5 players' selections using a fast keyboard/mouse matrix (e.g., keys `1`–`4` or `A`–`D` mapped per player, or one-click answer buttons next to each player's portrait), then hits `Space`/`Enter` to lock in and reveal the correct answer.
- Include an optional "Reveal Delay" / "Lock-In" toggle so players can't copy each other before the host presses Reveal, plus a simple Undo button in case the host misclicks someone's answer.
- No audio reliance is required to play (optional subtle SFX with a prominent Mute button, since Zoom audio sharing can be fiddly).

### Core Loop & Pacing
- 5 players using 5 distinct Monopoly-style holiday tokens (with optional AI fill for testing).
- Target runtime: ~25 minutes (~10–12 quiz beats total). Keep downtime low with a **shared quiz prompt per round**: everyone answers simultaneously, host logs all 5 picks, then the game resolves dice rolls and movement in brisk sequence.
- Movement & Dice: Answering correctly unlocks a dice roll (e.g., d6 + streak modifier); wrong answers either fizzle, trigger a tiny pity hop, or apply a penalty tile effect.
- Branching Board: Graph-based tiles with junction choices (e.g., Scenic Snow Route vs. Shortcut with hazard) that the host selects as the player calls out their route, plus environmental obstacles (Slippery Ice = slide +1, Snowdrift = skip next roll/lose 1 die, Wind Gust = push back 1, Gift/Hazard tiles).
- Win Condition: First to Summit/Workshop (or highest Star/Ornament score at Turn 10/12, with tie-breaker).

### Local Asset Generation Architecture
- Do NOT rely on external APIs or online asset stores at runtime.
- Generate a procedural/scripted Blender asset pipeline (`tools/blender/generate_assets.py`) runnable via `blender --background --python ...` that exports `.glb` assets to `res://assets/models/`:
  - 5 holiday tokens (normalized base pivot, beveled PBR materials, high-contrast player tint variants for video readability)
  - Modular board tiles (standard, junction, ice, drift, start, finish)
  - 3D dice mesh + obstacle props
- Include a local `data/questions.json` schema (id, category, prompt, choices[4], correct_index, difficulty, explanation) with at least 24 sample Christmas questions so a 25-minute session has zero repeats.

### Technical Deliverables (Godot 4)
1. Project layout (`project.godot`, `scenes/`, `scripts/`, `data/`, `tools/blender/`).
2. State machine (`GameManager` autoload): `TITLE -> SETUP_PLAYERS -> ROUND_QUIZ -> HOST_INPUT_LOCK -> REVEAL_ANSWER -> CHOOSE_PATH -> ROLL_AND_MOVE -> OBSTACLE_EFFECT -> NEXT_TURN -> GAME_OVER`.
3. Board graph & pathfinder supporting multi-way junctions, 5-player tile occupancy offsets (no overlapping tokens), smooth hop animations, and obstacle triggers.
4. Broadcast-friendly HUD:
   - Compact 5-player scoreboard along a safe edge (clear of typical Zoom side/top panels).
   - Large central question card + optional timer (host can pause/skip).
   - Fast host answer-entry grid (with lock-in status indicators that hide players' picks until Reveal).
   - Junction choice buttons, big dice readout, and a "Quick Test / Fast-Forward" debug toggle to verify a full match in under 2 minutes.
5. Brief `README.md` covering Ubuntu Godot 4 setup, running the Blender generator script, host keyboard shortcuts, and adding new questions.

Constraints:
- Prefer Godot 4 idiomatic signals, typed GDScript, and `Resource` classes for board/question data.
- Keep shaders lightweight so integrated GPUs run smoothly while encoding Zoom video simultaneously.
- Output working code and clear file-by-file instructions; note any assumptions explicitly.
