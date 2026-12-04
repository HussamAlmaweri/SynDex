from datetime import date, timedelta

PRIORITY_WEIGHT = {"High": 3, "Medium": 2, "Low": 1}


def generate_study_schedule(tasks, hours_per_day, start_date=None):
    if start_date is None:
        start_date = date.today()

    if hours_per_day <= 0:
        raise ValueError("Study hours must be greater than zero.")

    schedule = []
    warnings = []
    remaining = []

    for task in tasks:
        if task["status"] == "Completed":
            continue

        due = date.fromisoformat(task["due_date"])
        hours = float(task["estimated_hours"])

        if due < start_date:
            warnings.append(f"{task['title']} is overdue.")
            continue

        remaining.append(
            {
                "title": task["title"],
                "due_date": due,
                "priority": task["priority"],
                "hours": hours,
            }
        )

    # Earlier deadlines first; priority breaks ties.
    remaining.sort(
        key=lambda task: (task["due_date"], -PRIORITY_WEIGHT.get(task["priority"], 2))
    )

    current_day = start_date

    while current_day <= max(
        (task["due_date"] for task in remaining), default=start_date
    ):
        available = hours_per_day

        for task in remaining:
            if task["hours"] <= 0:
                continue

            # Do not schedule work after its deadline.
            if current_day > task["due_date"]:
                continue

            allocated = min(available, task["hours"])

            if allocated > 0:
                schedule.append(
                    {
                        "date": current_day.isoformat(),
                        "title": task["title"],
                        "hours": round(allocated, 2),
                    }
                )

                task["hours"] -= allocated
                available -= allocated

            if available <= 0:
                break

        current_day += timedelta(days=1)

    for task in remaining:
        if task["hours"] > 0.001:
            warnings.append(
                f"Not enough study time for {task['title']}: "
                f"{task['hours']:.1f} hours unscheduled."
            )

    return schedule, warnings
