# Festive Trail

A Christmas quiz board game for two to five teams, played over Zoom inside a giant snow globe. One person hosts and shares their screen. Nobody else installs anything.

Everyone answers the same question. Teams that get it right roll a die and climb the mountain, and most tiles have something waiting on them. First to Santa's workshop wins. Allow 30 to 40 minutes for 12 rounds.

## Start

```bash
sudo snap install godot-4   # once, if you don't have it
./play.sh
```

The first start takes up to a minute while Godot prepares the island.

**If you're playing as well as hosting:** don't open `data/questions.json`, because the answers are in it.

## Hosting a round

1. Read the question out. Photos start zoomed in and pull back as the timer runs.
2. Press **Space**. The screen counts down "3, 2, 1, SHOW!" and everyone holds up their answer at once.
3. Click each team's answer in the order of the cards, or type them, for example `BACDA`. The screen only shows who is locked in.
4. Press **Enter** to reveal the answer, then **Space** to roll the dice.
5. If a team is near a fork, ask which way they want to go and type `A` or `B` for each.
6. Watch what happens. Some tiles ask you something, such as who gets the snowball. The line at the bottom always says which keys to press.

| Key | What it does |
| --- | --- |
| Space or Enter | Do the next thing. During a scene it speeds things up |
| A to D | Answer for the highlighted team |
| X | That team didn't answer |
| 1 to 5, or click | Pick a team when a tile asks for one |
| Y / N | Say whether a team did their dare |
| Backspace | Clear the last answer |
| Left / Right, or click a card | Choose which team to enter |
| U | Take the round back and fix an answer. The dice and surprises stay the same |
| T | Pause or restart the timer |
| N | Swap the question for another one |
| M | Mute |
| F11 | Full screen |
| F9 | Quick test: the computer plays a whole match, fast. Press again to stop |

The game saves at the start of every round. If it closes by accident, choose **Carry on last game**.

## Zoom tips

- Do a test share before the day. On Wayland (Ubuntu's default), Zoom may only offer to share the whole screen. If so, press F11 in the game first.
- Tick **Share sound** when you start sharing, or nobody else hears the music.
- Tick **Optimize for video clip** too, so the animations look smooth for everyone.
- Enter answers with the keyboard. If you use the mouse, everyone can see where you click.

## Rules

- **Right answer:** roll one die and move. Two right in a row adds 1, and three or more adds 2.
- **Wrong answer:** hop forward 1.
- **Tailwind:** a team 9 or more behind the leader gets 2 extra, or 1 extra after a wrong answer.
- **Presents:** collect three for a sleigh ride, 6 tiles forward.
- **Forks:** the scenic way is longer and kinder. The shortcut is shorter and full of ice.
- **Final round:** two dice.
- **Winning:** once somebody reaches the workshop, that round is the last. If two teams finish together, the one with more correct answers wins, then the longest streak. After that it's a tie. If nobody arrives by the last round, the team furthest along wins.

A tile only does its thing when you land on it with the dice. Being pushed onto one does nothing.

### Tiles

| Tile | What happens |
| --- | --- |
| Present | Take a present |
| Baron Humbug | The grumpy mint plays a trick: shoves you back 3, swaps you with another team, or covers you in toffee (2 off your next roll). If you're holding a present he takes that instead. Now and then his soft centre shows, and he helps |
| Giant snowball | Throw it at a team. It knocks them back 2, or squashes a present if they have one |
| Secret Santa | A present for you and one to give away |
| Mountain express | Ride the train 5 tiles forward |
| Toboggan | Slide back 4, but find a present on the way |
| Yeti | Give him a present and he carries you forward 5. Otherwise he throws you: forward 4 or back 3 |
| Wheel | Eight prizes, two of them bad |
| Camera | Do a silly dare on Zoom. The host decides: forward 3 if it's good, 1 for trying |
| Cracker | Pull it with another team. The winner goes forward 2, and everyone gets a terrible joke |
| Cocoa | 2 extra on your next roll |
| Thin ice | Usually slide forward 2. Sometimes it cracks and you go back 1 |

### Breaking news

Every few rounds something happens to everybody.

| News | What it does |
| --- | --- |
| Northern Lights | Two dice for right answers |
| Who shook the globe? | Everyone is shaken 2 back to 2 forward |
| The Baron has stolen the quiz | Right answers get 2 extra, wrong answers go back 2 |
| Santa's fly-past | The last team gets a present and 3 tiles |
| Blizzard | Every roll is 2 less |
| Treasure hunt | First to show the camera an object wins a present and 1 tile |
| Power cut | Three right answers between you bring the lights back, and everyone gets 1 extra |
| The Baron on the prowl | He robs the leader's presents, or pushes them back 3 |

## Settings

The setup screen has the match length, the timer, **Surprises** (Calm turns the news off, Lively is every third round, Wild is every other round), camera dares on or off, music, sound and picture quality. Choose **Simple** pictures if the game is slow.

## Changing things

**Teams** are set on the setup screen: add, remove or rename them there, from two teams to five. The game remembers the teams from the last match. A fresh copy starts with those in `data/teams_public.json`. To start with your own, copy that file to `data/teams.json` and edit it. Git ignores that one, so your names stay on your computer.

**Dares, treasure hunts and cracker jokes** are in `data/challenges.json`.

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

After adding a photo, start the game with `./play.sh`, which prepares it. The game avoids questions from earlier matches until it has used nearly all of them.

**The island** is built and lit by Blender (version 5) from scripts:

```bash
blender -b --python tools/blender/models_folk.py -- export        # one file per family of models
python3 tools/world/paint_ground.py                               # after changing layout.py
blender -b --python tools/world/cache_props.py
blender -b --python tools/world/build_world.py -- bake            # about 5 minutes on a graphics card
godot-4 --headless --path . --script tools/world/import_world.gd
godot-4 --path . --resolution 320x180 --script tools/world/render_icons.gd
```

## A version for web browsers

**Play it at <https://hha21.github.io/christmas-quiz-2026/>.** The first visit downloads about 55 MB.

`tools/web/build.sh /path/to/Godot_v4.8-stable_linux.x86_64` makes a version that plays in a browser, on a computer, tablet or phone, with nothing to install. It ends up in `.shots/web/site`, and zipped in `.shots/web/festive-trail-web.zip`, ready for any web host. `tools/web/publish.sh` puts it online: it pushes the files to the `gh-pages` branch, which GitHub serves. It needs the standard Godot with its export templates, because the C# edition can't export to the web.

The browser version leaves out `data/teams.json` and starts with the teams in `data/teams_public.json`. Browsers have a simpler renderer, so `assets/shaders/screen.gdshaderinc` does the colour work there. It has no moon shadows or firework light on the snow, and it starts with the Simple picture.

## Tests

```bash
tests/run_all.sh          # everything, one to two minutes. Windows open while it runs
tests/run_all.sh rules    # only the checks that need no window
```

This simulates 4,500 matches (1,500 for each level of surprises), plays through the game with real key presses, acts out every event and checks where everybody ends up. Pictures go in `.shots/tests/`. `tests/acts.gd` films any scene as a sheet of twelve pictures.

## How it fits together

- `scripts/rules/`: the board, the dice and what each event does. No graphics, so it can be tested quickly
- `scripts/core/`: the state machine with undo and saving, questions, settings and sound
- `scripts/world/`: the island, camera, characters and scenes. `acts.gd` acts out each event as a list of timed steps
- `scripts/hud/`: everything flat on the screen
- `tools/`: the Blender and Python scripts that made the island

Credits for photos, fonts, music and sounds are in [CREDITS.md](CREDITS.md).
