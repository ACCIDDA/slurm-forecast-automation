#!/usr/bin/env Rscript
# Helloworld validation figure generator using R / ggplot2.
# Usage:
#   Rscript scripts/generate_validation_figure.R --run-dir <dir> --output <png>

suppressPackageStartupMessages({
  library(jsonlite)
  library(ggplot2)
})

parse_args <- function(args) {
  out <- list()
  i <- 1
  while (i <= length(args)) {
    if (args[i] == "--run-dir" && i < length(args)) {
      out$run_dir <- args[i + 1]
      i <- i + 2
    } else if (args[i] == "--output" && i < length(args)) {
      out$output <- args[i + 1]
      i <- i + 2
    } else {
      i <- i + 1
    }
  }
  if (is.null(out$run_dir) || is.null(out$output)) {
    stop("Usage: Rscript generate_validation_figure.R --run-dir <dir> --output <png>")
  }
  out
}

args <- parse_args(commandArgs(trailingOnly = TRUE))

ref_data <- fromJSON(file.path(args$run_dir, "reference_data.json"), simplifyVector = FALSE)
summary_data <- fromJSON(file.path(args$run_dir, "nowcast_summary.json"), simplifyVector = FALSE)

obs_rows <- list()
pred_rows <- list()

for (res in summary_data$results) {
  target <- res$target
  is_fallback <- isTRUE(res$fallback_to_data_as_is)
  label <- if (is_fallback) paste0(target, " [FALLBACK]") else target

  series <- ref_data$series[[target]]
  for (pt in series) {
    obs_rows[[length(obs_rows) + 1]] <- data.frame(
      target_label = label,
      date = as.Date(pt$date),
      observed = as.numeric(pt$observed),
      stringsAsFactors = FALSE
    )
  }

  for (pr in res$predictions) {
    pred_rows[[length(pred_rows) + 1]] <- data.frame(
      target_label = label,
      date = as.Date(pr$date),
      point = as.numeric(pr$point),
      lower_95 = as.numeric(pr$lower_95),
      upper_95 = as.numeric(pr$upper_95),
      stringsAsFactors = FALSE
    )
  }
}

obs_df <- do.call(rbind, obs_rows)
pred_df <- do.call(rbind, pred_rows)

# Preserve target ordering from nowcast_summary.json
ordered_labels <- vapply(
  summary_data$results,
  function(r) if (isTRUE(r$fallback_to_data_as_is)) paste0(r$target, " [FALLBACK]") else r$target,
  character(1)
)
obs_df$target_label <- factor(obs_df$target_label, levels = ordered_labels)
pred_df$target_label <- factor(pred_df$target_label, levels = ordered_labels)

n_panels <- length(ordered_labels)
n_cols <- if (n_panels > 1) 2 else 1
n_rows <- ceiling(n_panels / n_cols)

p <- ggplot() +
  geom_ribbon(
    data = pred_df,
    aes(x = date, ymin = lower_95, ymax = upper_95, fill = "95% Prediction Interval"),
    alpha = 0.25
  ) +
  geom_line(
    data = obs_df,
    aes(x = date, y = observed, color = "Observed"),
    linewidth = 0.8
  ) +
  geom_point(
    data = obs_df,
    aes(x = date, y = observed, color = "Observed"),
    size = 1.6
  ) +
  geom_line(
    data = pred_df,
    aes(x = date, y = point, color = "Nowcast / Forecast"),
    linewidth = 0.8
  ) +
  geom_point(
    data = pred_df,
    aes(x = date, y = point, color = "Nowcast / Forecast"),
    size = 1.8
  ) +
  facet_wrap(~ target_label, scales = "free_y", ncol = n_cols) +
  scale_color_manual(
    name = NULL,
    values = c("Observed" = "#2563EB", "Nowcast / Forecast" = "#EA580C")
  ) +
  scale_fill_manual(
    name = NULL,
    values = c("95% Prediction Interval" = "#FB923C")
  ) +
  labs(
    title = paste("Validation Figure — Run", summary_data$run_id),
    subtitle = sprintf(
      "Targets: %d  |  Fallbacks-to-data-as-is: %d",
      summary_data$total_targets,
      summary_data$fallback_count
    ),
    x = NULL,
    y = "Value"
  ) +
  theme_minimal(base_size = 11) +
  theme(
    legend.position = "top",
    plot.background = element_rect(fill = "white", color = NA),
    panel.background = element_rect(fill = "white", color = "#E2E8F0"),
    strip.text = element_text(face = "bold", hjust = 0),
    plot.title = element_text(face = "bold")
  )

dir.create(dirname(args$output), recursive = TRUE, showWarnings = FALSE)
ggsave(
  filename = args$output,
  plot = p,
  width = 10,
  height = max(3.5, 2.8 * n_rows),
  dpi = 150,
  bg = "white"
)

cat(sprintf("[generate_validation_figure.R] Saved %s\n", args$output))
