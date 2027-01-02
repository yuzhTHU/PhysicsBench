"""Single source of truth for all benchmark model calls."""
EFFORT = "medium"


def check_cmd(cmd):
    if cmd.count("--effort") != 1 or cmd[cmd.index("--effort")+1] != EFFORT:
        raise ValueError("Unexpected effort in job. Do not reuse it in this run.")


def check_spec(spec):
    if spec[-1] != EFFORT:
        raise ValueError(f"{spec[0]}: expected {EFFORT}")
