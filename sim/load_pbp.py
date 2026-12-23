"""Load nflverse play-by-play (regular season, 2016-2025) into one compact table.

Usage: python3 load_pbp.py <data_dir> <out_pickle>
"""
import sys
import glob
import pandas as pd

COLS = [
    "game_id", "play_id", "season", "season_type", "week", "posteam", "defteam",
    "qtr", "down", "ydstogo", "yardline_100", "yards_gained", "play_type",
    "qb_kneel", "qb_spike", "sack", "interception", "fumble_lost", "touchdown",
    "td_team", "return_touchdown", "safety", "first_down", "first_down_penalty",
    "penalty", "fixed_drive", "fixed_drive_result", "series", "series_success",
    "half_seconds_remaining", "game_seconds_remaining", "game_half",
    "score_differential", "xpass", "ep", "epa", "wp", "field_goal_result",
    "kick_distance", "extra_point_result", "two_point_conv_result",
    "punt_blocked", "kickoff_attempt", "own_kickoff_recovery", "out_of_bounds",
    "posteam_score", "defteam_score", "posteam_score_post", "defteam_score_post",
    "rush", "pass", "desc", "qb_scramble", "rusher_player_id", "passer_player_id",
    "receiver_player_id", "incomplete_pass", "complete_pass", "qb_dropback",
]


def main(data_dir, out_path):
    frames = []
    for path in sorted(glob.glob(f"{data_dir}/play_by_play_*.csv.gz")):
        df = pd.read_csv(path, usecols=COLS, low_memory=False)
        df = df[df.season_type == "REG"].copy()
        df["row"] = range(len(df))
        frames.append(df)
        print(path.split("/")[-1], len(df), "regular season rows")
    pbp = pd.concat(frames, ignore_index=True)
    pbp.to_pickle(out_path)
    print("total rows", len(pbp), "games", pbp.game_id.nunique(), "->", out_path)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
