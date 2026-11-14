from engine.adme_schema import ADME_SCHEMA


def assemble_final_adme(correlated):
    """
    Convert flat field-level correlation results into the
    frozen nested ADME structure.

    The assembler does not change, average, or reinterpret values.
    It only places the correlated results into the correct ADME fields.
    """

    final_adme = {}

    for section, fields in ADME_SCHEMA.items():
        final_adme[section] = {}

        for field in fields:
            flat_field = f"{section}.{field}"
            result = correlated.get(flat_field)

            if result is None:
                final_adme[section][field] = None
                continue

            final_adme[section][field] = result

    return final_adme