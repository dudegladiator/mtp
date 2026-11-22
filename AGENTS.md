# Project conventions

- Name Python modules and packages by their domain or responsibility.
- Work toward the complete MTP system: paper reproductions, verified simulations, policy comparisons, and a final professor-facing demonstration. Scheduling is an internal planning aid.
- Name research notes, result directories, tests, and reviews by topic or experiment. Deliver functionality in focused pull requests without weekly demo requirements.
- Keep model calculations in `src/mtp/`. Put command-line entry points in `src/mtp/cli/` and have them call the model code.
- Organize tests by the responsibility they verify.
- Add packages when the implemented functionality needs them. Keep changes small and avoid speculative structure.
- Commit and push completed, verified changes for authorized work to the active pull request using Harsh's personal GitHub account. Harsh reviews and merges on GitHub.
