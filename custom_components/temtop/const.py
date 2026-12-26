"""Constants for the Temtop integration."""

from datetime import timedelta

DOMAIN = "temtop"

# The monitors run on battery, so read them rarely and disconnect.
SCAN_INTERVAL = timedelta(hours=1)
# After a failed read, try again sooner than the next regular one.
RETRY_INTERVAL = timedelta(minutes=15)
# Keep showing the last good reading for this long while reads fail.
STALE_TOLERANCE = timedelta(hours=3)
# Set the clock of a monitor that is off by more than this. Readings carry the time
# of the last measurement, taken once a minute, so a right clock can look up to a
# minute slow.
CLOCK_TOLERANCE = timedelta(minutes=2)
