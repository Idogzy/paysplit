from types import SimpleNamespace

from services.allocation import calculate_allocations


def make_rule(
    allocation_type,
    fixed_amount_kobo=None,
    percentage_basis_points=None
):
    return SimpleNamespace(
        allocation_type=allocation_type,
        fixed_amount_kobo=fixed_amount_kobo,
        percentage_basis_points=percentage_basis_points
    )


def test_fixed_allocation():
    rules = [
        make_rule("fixed", fixed_amount_kobo=200000)
    ]

    allocations, remaining, skipped = calculate_allocations(1000000, rules)

    assert allocations[0][1] == 200000
    assert remaining == 800000
    assert skipped is False


def test_percentage_uses_original_salary():
    rules = [
        make_rule("percentage", percentage_basis_points=2000),
        make_rule("percentage", percentage_basis_points=3000)
    ]

    allocations, remaining, skipped = calculate_allocations(1000000, rules)

    assert [amount for rule, amount in allocations] == [200000, 300000]
    assert remaining == 500000
    assert skipped is False


def test_insufficient_fixed_allocation_is_skipped():
    rules = [
        make_rule("fixed", fixed_amount_kobo=800000),
        make_rule("fixed", fixed_amount_kobo=400000)
    ]

    allocations, remaining, skipped = calculate_allocations(1000000, rules)

    assert [amount for rule, amount in allocations] == [800000]
    assert remaining == 200000
    assert skipped is True


def test_skipped_rule_does_not_stop_later_rules():
    rules = [
        make_rule("fixed", fixed_amount_kobo=1200000),
        make_rule("fixed", fixed_amount_kobo=300000)
    ]

    allocations, remaining, skipped = calculate_allocations(1000000, rules)

    assert [amount for rule, amount in allocations] == [300000]
    assert remaining == 700000
    assert skipped is True


def test_percentage_rounds_down_to_whole_kobo():
    rules = [
        make_rule("percentage", percentage_basis_points=3333)
    ]

    allocations, remaining, skipped = calculate_allocations(1001, rules)

    assert allocations[0][1] == 333
    assert remaining == 668
    assert skipped is False


def test_full_percentage_allocation():
    rules = [
        make_rule("percentage", percentage_basis_points=10000)
    ]

    allocations, remaining, skipped = calculate_allocations(100000, rules)

    assert allocations[0][1] == 100000
    assert remaining == 0
    assert skipped is False


def test_zero_percentage_is_skipped():
    rules = [
        make_rule("percentage", percentage_basis_points=0),
        make_rule("fixed", fixed_amount_kobo=20000)
    ]

    allocations, remaining, skipped = calculate_allocations(100000, rules)

    assert [amount for rule, amount in allocations] == [20000]
    assert remaining == 80000
    assert skipped is True