def cas_check_digit_is_valid(cas_number):
    """Return whether a CAS Registry Number's last digit is its check digit.

    The check digit is the sum of the other digits, each multiplied by its position
    counted from the right starting at 1, modulo 10. cas_number is the bare number,
    such as 50-78-2, and must already match the CAS format.
    """
    digits = cas_number.replace('-', '')
    body, check_digit = digits[:-1], int(digits[-1])
    total = sum(position * int(digit) for position, digit in enumerate(reversed(body), start=1))
    return total % 10 == check_digit
