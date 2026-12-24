# Festive Trail

A Christmas quiz board game for five teams, made to be played over Zoom. One person hosts and shares their screen. Nobody else installs anything.

Teams answer a question together, then everyone who got it right rolls a die and moves up the mountain. First to Santa's workshop wins. A match takes about 25 minutes.

## Start

```bash
sudo snap install godot-4   # once, if you don't have it
./play.sh
```

The first start takes a few seconds longer while Godot prepares the pictures and models.

**If you're playing as well as hosting:** don't open `data/questions.json`, because the answers are in it.

## Hosting a round

1. Read the question out. Photos start zoomed in and pull back as the timer runs.
2. Press **Space**. The screen counts down "3, 2, 1, SHOW!" and everyone holds up their answer at once.
3. Type the five answers in the order of the cards, for example `BACDA`. The screen only shows who is locked in.
4. Press **Enter** to reveal the answer, then **Space** to roll the dice.
5. If a team is near a fork, ask which way they want to go and type `A` or `B` for each.

| Key | What it does |
| --- | --- |
| Space or Enter | Do the next thing |
| A to D, or 1 to 4 | Answer for the highlighted team |
| X or 0 | That team didn't answer |
| Backspace | Clear the last answer |
| Left / Right, or click a card | Choose which team to enter |
| U | After the reveal: take the round back and fix an answer. The dice stay the same |
| T | Pause or restart the timer |
| N | Swap the question for another one |
| M | Mute |
| F11 | Full screen |
| F9 | Quick test: the computer plays a whole match, fast. Press again to stop |

The game saves at the start of every round. If it closes by accident, choose **Carry on last game**.

## Zoom tips

- Do a test share before the day. On Wayland (Ubuntu's default), Zoom may only offer to share the whole screen. If so, press F11 in the game first.
- For sound, tick **Share sound** when you start sharing. The game works fine without it.
- Enter answers with the keyboard. If you use the mouse, everyone can see where you click.

## Rules

- **Right answer:** roll one die and move. Two right in a row adds 1, and three or more adds 2.
- **Wrong answer:** hop forward 1.
- **Gift:** hop on 2. **Ice:** slide on 1. **Wind:** back 1. **Snowdrift:** 2 off your next roll.
- These only happen once per move, so landing on a second special tile does nothing.
- **Forks:** the scenic route is longer and has gifts. The shortcut is 3 tiles shorter and has hazards.
- **Final round:** two dice.
- **Winning:** once somebody reaches the workshop, that round is the last. If two teams finish together, the one with more correct answers wins, then the longest streak. After that it's a tie. If nobody arrives by the last round, the team furthest along wins.

## Changing things

**Teams** are in `data/teams.json`. You can also edit them on the setup screen for one match.

**Questions** are in `data/questions.json`. Copy an existing line and change it:

| Field | Meaning |
| --- | --- |
| `id` | Any unique name |
| `category` | `photo`, `tradition`, `screen` or `trivia` |
| `prompt` | The question |
| `choices` | Exactly four answers |
| `correct_index` | 0 for A, 1 for B, 2 for C, 3 for D |
| `difficulty` | 1 to 3. For your information only |
| `explanation` | The fact shown after the reveal |
| `image`, `focus` | Photo questions only: a file in `assets/photos/`, and where the zoom starts (`[0, 0]` is top left, `[1, 1]` is bottom right) |
| `home` | Optional. A country with a head start on this question. Each match uses at most one per country if it can |

After adding a photo, run `godot-4 --headless --path . --import` once. The game avoids questions from earlier matches until it has used nearly all of them.

**Board, models and sounds** come from scripts:

```bash
python3 tools/board/generate_board.py
python3 tools/audio/generate_sfx.py
blender --background --python tools/blender/generate_assets.py
```

## Tests

```bash
tests/run_all.sh
```

This simulates 1,500 matches, plays one full match by itself, and checks the controls. Screenshots go in `.shots/`.

## How it fits together

- `scripts/game_manager.gd`: the state machine, undo and autosave
- `scripts/match_rules.gd`: dice, movement and winning
- `scripts/board_graph.gd`: the trail and its forks
- `scripts/board_view.gd`: the 3D board, tokens and dice
- `scripts/hud.gd` and the `*_panel.gd` files: everything on screen

Photo and font credits are in [CREDITS.md](CREDITS.md).
