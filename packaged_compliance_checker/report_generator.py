def violation_count(inspection):
    if not inspection.violation_details:
        return 0
    return sum(1 for line in inspection.violation_details.splitlines() if line.strip())
