"""Load nflverse participation files into one table of defenders in the box per play.

Usage: python3 load_part.py <participation_dir> <out_pickle>
"""
import sys
import glob
import pandas as pd

COLS = ["nflverse_game_id", "play_id", "defenders_in_box", "number_of_pass_rushers",
        "offense_formation", "offense_personnel"]


def main(data_dir, out_path):
    files = sorted(glob.glob(f"{data_dir}/pbp_participation_*.csv"))
    part = pd.concat([pd.read_csv(f, usecols=COLS, low_memory=False) for f in files], ignore_index=True)
    part = part.rename(columns={"nflverse_game_id": "game_id"}).drop_duplicates(["game_id", "play_id"])
    part.to_pickle(out_path)
    print(f"{len(files)} files, {len(part):,} plays -> {out_path}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
