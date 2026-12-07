# Build play-by-play for just-finished games straight from the NFL's raw feed (usually out ~15 min after
# the final), instead of waiting for nflverse's nightly release. Used by the automatic game-end pipeline.
# Usage: Rscript nfl/build_pbp.R 2026_14_HOU_PIT [more ids]   ->  nfl/raw/live_pbp.csv (games that built)
ids <- commandArgs(trailingOnly = TRUE)
out <- list()
for (id in ids) {
  pbp <- tryCatch(suppressMessages(nflfastR::build_nflfastR_pbp(id, rules = FALSE)),
                  error = function(e) { message(id, ": not available yet (", conditionMessage(e), ")"); NULL })
  if (!is.null(pbp) && nrow(pbp) > 0 && any(grepl("END GAME", pbp$desc))) {
    out[[id]] <- pbp
    message(id, ": built ", nrow(pbp), " plays")
  } else if (!is.null(pbp)) message(id, ": feed not final yet")
}
dir.create("nfl/raw", showWarnings = FALSE, recursive = TRUE)
if (length(out)) data.table::fwrite(data.table::rbindlist(out, fill = TRUE), "nfl/raw/live_pbp.csv")
