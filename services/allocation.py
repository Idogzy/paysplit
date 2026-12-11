"""Pure helpers for calculating salary allocations from split rules."""

def calculate_allocations(
    salary_amount_kobo: int,
    rules: list
) -> tuple[list, int, bool]:
    """Apply ordered allocation rules to a salary amount.

    Percentage rules are calculated against the original salary, while both
    percentage and fixed allocations must fit within the remaining balance.

    Args:
        salary_amount_kobo: Salary available for allocation, in kobo.
        rules: Ordered rule objects with allocation type and amount fields.

    Returns:
        A tuple of successful ``(rule, amount_kobo)`` pairs, the unallocated
        balance in kobo, and whether any rule was skipped.
    """

    remaining = salary_amount_kobo
    allocations = []
    skipped = False

    for rule in rules:
        if rule.allocation_type == "fixed":
            amount = rule.fixed_amount_kobo

        elif rule.allocation_type == "percentage":
            # Integer division rounds fractional kobo down and avoids
            # introducing non-integer monetary amounts.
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