These are examples; the specifics of a problem can call for something quite different.

- Non-overlapping options (exactly one holds at a time): one-hot.
- Logs: a side effect, not part of a function's result.
- Rate limiting: a queue.
- Independent tasks: run in parallel.
- Grouping a burst of events into one: a time window (debounce).
- Money: whole cents (or a decimal type), never floating-point numbers.
- Time: stored in UTC, converted only when shown.
