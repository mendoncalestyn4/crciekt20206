# Charts being built, set aside for the features' update

The owner, 23 December, about 13:50 IST: "Finish the features. Push that and then so these charts", "Try to finish as soon as you can".

`player-page.patch.gz` holds the player page's nine picked charts (22A, 23A, 24B, 25E, 25H, 26D, 27B, 28E, 29A), with the drawing of 23D, 28G
and 29D for Insights: finished and looked at on five players, their own tests still to write. Put it back once the features' update is out:

    zcat design/chart-ideas/building/player-page.patch.gz | git apply && (cd web && npm run build)

Then delete this folder.
