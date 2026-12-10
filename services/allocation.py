def calculate_allocations(
    salary_amount_kobo: int,
    rules: list
) -> tuple[list, int, bool]:

    remaining = salary_amount_kobo
    allocations = []
    skipped = False

    for rule in rules:
        if rule.allocation_type == "fixed":
            amount = rule.fixed_amount_kobo

        elif rule.allocation_type == "percentage":
            amount = (
                salary_amount_kobo
                * rule.percentage_basis_points
            ) // 10000

        else:
            skipped = True
            continue

        if amount is None or amount <= 0 or amount > remaining:
            skipped = True
            continue

        allocations.append((rule, amount))
        remaining -= amount

    return allocations, remaining, skipped