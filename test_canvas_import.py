from canvas_importer import parse_canvas_calendar, save_canvas_assignments

sample_ics = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Syndex Test//EN
BEGIN:VEVENT
UID:cis375-final-project-test
DTSTART:20261210T235900
SUMMARY:CIS 375 Final Project
DESCRIPTION:Submit the final project
END:VEVENT
BEGIN:VEVENT
UID:cis427-homework-test
DTSTART:20261207T180000
SUMMARY:CIS 427 Homework
DESCRIPTION:Complete the homework
END:VEVENT
END:VCALENDAR
"""

assignments = parse_canvas_calendar(sample_ics)

print("Parsed assignments:", len(assignments))

for assignment in assignments:
    print(assignment["title"], "-", assignment["due_date"])

added, updated = save_canvas_assignments(assignments)

print("Added:", added)
print("Updated:", updated)
