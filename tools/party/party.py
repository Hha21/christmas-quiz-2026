#!/usr/bin/env python3
"""Take part in a Festive Trail match from the command line. Players are 1 to 5; the host is 6.

  party.py next 3                     wait for your turn, and read what has happened since your last one
  party.py reply 3 "B" "Your words"   answer it: your pick, then what you say out loud
"""
import glob
import json
import os
import sys
import time

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../.shots/party")


def waiting(me):
    for path in sorted(glob.glob(f"{FOLDER}/ask_*.json")):
        ask = json.load(open(path))
        if me in ask["to"] and not os.path.exists(f"{FOLDER}/reply_{ask['id']:03d}_{me}.json"):
            return ask
    return None


def news(me):
    path, mark = f"{FOLDER}/feed.txt", f"{FOLDER}/read_{me}"
    lines = open(path).read().splitlines() if os.path.exists(path) else []
    seen = int(open(mark).read()) if os.path.exists(mark) else 0
    open(mark, "w").write(str(len(lines)))
    return lines[seen:]


def main():
    me = int(sys.argv[2]) - 1
    if sys.argv[1] == "next":
        for _ in range(200):
            ask = waiting(me)
            if ask:
                print("\n".join(news(me)))
                print(f"\n>>> YOUR TURN (SAY: at most {ask['limit']} characters)\n{ask['text']}")
                return
            if os.path.exists(f"{FOLDER}/over"):
                print("\n".join(news(me)) + "\nTHE PARTY IS OVER. Stop here.")
                return
            time.sleep(0.5)
        print("Nothing yet. Run the same command again.")
        return
    ask = waiting(me)
    pick, say = sys.argv[3].strip(), " ".join(sys.argv[4].split())
    problem = None
    if not ask:
        problem = "it isn't your turn; use 'next'"
    elif ask["options"] and pick.upper() not in ask["options"]:
        problem = f"PICK must be one of {ask['options']}"
    elif not ask["options"] and not 1 <= len(pick) <= 12:
        problem = "PICK must be 1 to 12 characters"
    elif not 1 <= len(say) <= ask["limit"]:
        problem = f"SAY is {len(say)} characters; the limit is {ask['limit']}"
    elif any(ord(c) > 0x24F and not 0x2010 <= ord(c) <= 0x2026 for c in say + pick):
        problem = "plain text only, no emoji"
    if problem:
        sys.exit(f"Not sent: {problem}")
    path = f"{FOLDER}/reply_{ask['id']:03d}_{me}.json"
    with open(path + ".tmp", "w") as f:
        json.dump({"pick": pick.upper() if ask["options"] else pick, "say": say}, f)
    os.rename(path + ".tmp", path)
    print("Sent. Now run 'next' again.")


main()
