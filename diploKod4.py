from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Dict, List

import pandas as pd
import streamlit as st


@dataclass
class ApartmentResult:
    apartment: str
    floor: int
    floor_weight: float
    fixed_part: float
    variable_part: float
    total_payment: float


def parse_apartment_names(raw: str) -> List[str]:
    names = [x.strip() for x in str(raw).split(",") if x.strip()]
    return names


def get_floor_weight(
    floor: int,
    include_first_floor_in_variable: bool,
    include_second_floor_in_variable: bool,
) -> float:
    """
    Հարկային կշռի ընտրություն՝ checkbox-ների հիման վրա

    Տարբերակներ․
    1) Եթե 1-ին հարկը մասնակցում է -> h_r = r
    2) Եթե 1-ինը չի մասնակցում, բայց 2-րդը մասնակցում է -> h_r = max(r - 1, 0)
    3) Եթե ոչ 1-ինը, ոչ 2-րդը չեն մասնակցում -> h_r = max(r - 2, 0)
    """

    if include_first_floor_in_variable:
        return float(floor)

    if include_second_floor_in_variable:
        return float(max(floor - 1, 0))

    return float(max(floor - 2, 0))


def calculate_payments(
    total_cost: float,
    fixed_cost: float,
    floor_to_apartments: Dict[int, List[str]],
    include_first_floor_in_variable: bool = False,
    include_second_floor_in_variable: bool = True,
) -> List[ApartmentResult]:
    """
    Վերջնական մոդել՝

        C = C_f + C_v

        x_r = C_f / m + C_v * h_r / (a_r * sum(h_t))

    որտեղ
        - C_f : ֆիքսված մաս
        - C_v : փոփոխական մաս
        - m   : ընդհանուր բնակարանների քանակ
        - a_r : r-րդ հարկի բնակարանների քանակ
        - h_r : հարկային կշիռ
    """

    if total_cost < 0:
        raise ValueError("Ընդհանուր ծախսը չի կարող բացասական լինել։")

    if fixed_cost < 0:
        raise ValueError("Ֆիքսված մասը չի կարող բացասական լինել։")

    if fixed_cost > total_cost:
        raise ValueError("Ֆիքսված մասը չի կարող մեծ լինել ընդհանուր ծախսից։")

    if not floor_to_apartments:
        raise ValueError("Գոնե մեկ հարկ պետք է լինի։")

    total_apartments = sum(len(apts) for apts in floor_to_apartments.values())
    if total_apartments == 0:
        raise ValueError("Գոնե մեկ բնակարան պետք է լինի։")

    variable_cost = total_cost - fixed_cost
    fixed_per_apartment = fixed_cost / total_apartments

    floor_weights = {
        floor: get_floor_weight(
            floor=floor,
            include_first_floor_in_variable=include_first_floor_in_variable,
            include_second_floor_in_variable=include_second_floor_in_variable,
        )
        for floor in floor_to_apartments.keys()
    }

    sum_floor_weights = sum(floor_weights.values())

    results: List[ApartmentResult] = []

    # Եթե բոլոր հարկային կշիռները 0 են,
    # փոփոխական մասն էլ հավասար բաժանենք բոլոր բնակարանների միջև
    if sum_floor_weights == 0:
        variable_per_apartment = variable_cost / total_apartments
        for floor in sorted(floor_to_apartments.keys()):
            for apartment in floor_to_apartments[floor]:
                total_payment = fixed_per_apartment + variable_per_apartment
                results.append(
                    ApartmentResult(
                        apartment=apartment,
                        floor=floor,
                        floor_weight=floor_weights[floor],
                        fixed_part=round(fixed_per_apartment, 2),
                        variable_part=round(variable_per_apartment, 2),
                        total_payment=round(total_payment, 2),
                    )
                )
    else:
        for floor in sorted(floor_to_apartments.keys()):
            apartments = floor_to_apartments[floor]
            apartment_count_on_floor = len(apartments)
            floor_weight = floor_weights[floor]

            # տվյալ հարկի ընդհանուր փոփոխական գումարը
            floor_variable_total = variable_cost * floor_weight / sum_floor_weights

            # տվյալ հարկի մեկ բնակարանի փոփոխական մասը
            variable_per_apartment = floor_variable_total / apartment_count_on_floor

            for apartment in apartments:
                total_payment = fixed_per_apartment + variable_per_apartment
                results.append(
                    ApartmentResult(
                        apartment=apartment,
                        floor=floor,
                        floor_weight=round(floor_weight, 2),
                        fixed_part=round(fixed_per_apartment, 2),
                        variable_part=round(variable_per_apartment, 2),
                        total_payment=round(total_payment, 2),
                    )
                )

    # Կլորացման փոքր տարբերությունը ուղղենք վերջին բնակարանով
    rounded_sum = round(sum(r.total_payment for r in results), 2)
    delta = round(total_cost - rounded_sum, 2)

    if results and delta != 0:
        results[-1].total_payment = round(results[-1].total_payment + delta, 2)

    return results


st.set_page_config(
    page_title="Վերելակի գումարի հաշվիչ",
    page_icon="🏢",
    layout="wide",
)

st.title("Վերելակի գումարի հաշվիչ")
st.caption(
    "Ֆիքսված մաս + փոփոխական մաս, որտեղ փոփոխական մասը նախ բաժանվում է հարկերի միջև, հետո՝ տվյալ հարկի բնակարանների միջև։"
)

st.subheader("Օգտագործվող բանաձևը")

st.latex(r"x_r = \frac{C_f}{m} + C_v \cdot \frac{h_r}{a_r \sum_{t=1}^{n} h_t}")

st.markdown(
    r"""
որտեղ՝

- \(C = C_f + C_v\)
- \(C_f\) — ֆիքսված մաս
- \(C_v\) — փոփոխական մաս
- \(m\) — ընդհանուր բնակարանների քանակ
- \(a_r\) — \(r\)-րդ հարկի բնակարանների քանակ
- \(h_r\) — հարկային կշիռ
- \(x_r\) — \(r\)-րդ հարկի մեկ բնակարանի վճար
"""
)

with st.sidebar:
    st.header("Կարգավորումներ")

    total_cost = st.number_input(
        "Ընդհանուր ամսական ծախս (C)",
        min_value=0.0,
        value=40000.0,
        step=1000.0,
    )

    fixed_cost = st.number_input(
        "Ֆիքսված մաս (C_f)",
        min_value=0.0,
        value=16000.0,
        step=1000.0,
    )

    include_first_floor_in_variable = st.checkbox(
        "1-ին հարկն էլ թող մասնակցի փոփոխական մասին",
        value=False,
    )

    include_second_floor_in_variable = st.checkbox(
        "2-րդ հարկն էլ թող մասնակցի փոփոխական մասին",
        value=True,
    )

    st.subheader("Հարկային կշիռ")

    if include_first_floor_in_variable:
        st.latex(r"h_r = r")
    elif include_second_floor_in_variable:
        st.latex(r"h_r = \max(r - 1, 0)")
    else:
        st.latex(r"h_r = \max(r - 2, 0)")

st.subheader("Մուտքային տվյալներ")

default_df = pd.DataFrame(
    [
        {"floor": 1, "apartments": "11,12"},
        {"floor": 2, "apartments": "21,22"},
        {"floor": 3, "apartments": "31"},
        {"floor": 4, "apartments": "41,42,43"},
    ]
)

edited_df = st.data_editor(
    default_df,
    num_rows="dynamic",
    use_container_width=True,
    hide_index=True,
    column_config={
        "floor": st.column_config.NumberColumn(
            "Հարկ",
            min_value=1,
            step=1,
            required=True,
        ),
        "apartments": st.column_config.TextColumn(
            "Բնակարաններ (ստորակետերով)",
            help="Օրինակ՝ 11,12,13",
            required=True,
        ),
    },
)

calculate_btn = st.button("Հաշվել", type="primary", use_container_width=True)

if calculate_btn:
    try:
        if fixed_cost > total_cost:
            raise ValueError("Ֆիքսված մասը չի կարող մեծ լինել ընդհանուր ծախսից։")

        df = edited_df.copy()

        if "floor" not in df.columns or "apartments" not in df.columns:
            raise ValueError("Աղյուսակում պետք է լինեն floor և apartments սյունակներ։")

        df["floor"] = pd.to_numeric(df["floor"], errors="raise").astype(int)
        df["apartments"] = df["apartments"].astype(str).str.strip()

        df = df[(df["floor"] >= 1) & (df["apartments"] != "")].copy()

        if df.empty:
            raise ValueError("Գոնե մեկ հարկ ու բնակարան պետք է լրացնել։")

        floor_to_apartments: Dict[int, List[str]] = {}

        for _, row in df.iterrows():
            floor = int(row["floor"])
            apartments = parse_apartment_names(row["apartments"])

            if not apartments:
                raise ValueError(f"{floor}-րդ հարկի համար բնակարաններ նշված չեն։")

            if floor not in floor_to_apartments:
                floor_to_apartments[floor] = []

            floor_to_apartments[floor].extend(apartments)

        # Կրկնվող բնակարանների ստուգում
        seen = set()
        for floor, apartments in floor_to_apartments.items():
            for ap in apartments:
                key = (floor, ap)
                if key in seen:
                    raise ValueError(
                        f"Կրկնվող բնակարան է հայտնաբերվել՝ {ap} ({floor}-րդ հարկ)"
                    )
                seen.add(key)

        results = calculate_payments(
            total_cost=total_cost,
            fixed_cost=fixed_cost,
            floor_to_apartments=floor_to_apartments,
            include_first_floor_in_variable=include_first_floor_in_variable,
            include_second_floor_in_variable=include_second_floor_in_variable,
        )

        result_df = pd.DataFrame([asdict(r) for r in results])

        st.subheader("Արդյունք ըստ բնակարանների")
        st.dataframe(result_df, use_container_width=True, hide_index=True)

        floor_summary = (
            result_df.groupby("floor", as_index=False)
            .agg(
                apartments_count=("apartment", "count"),
                floor_weight=("floor_weight", "first"),
                floor_fixed_total=("fixed_part", "sum"),
                floor_variable_total=("variable_part", "sum"),
                floor_total=("total_payment", "sum"),
            )
            .sort_values("floor")
        )

        st.subheader("Արդյունք ըստ հարկերի")
        st.dataframe(floor_summary, use_container_width=True, hide_index=True)

        total_apartments = len(result_df)
        variable_cost = total_cost - fixed_cost
        distributed_total = round(float(result_df["total_payment"].sum()), 2)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Բնակարանների քանակ", total_apartments)
        c2.metric("Ֆիքսված մաս", f"{fixed_cost:,.2f}")
        c3.metric("Փոփոխական մաս", f"{variable_cost:,.2f}")
        c4.metric("Բաշխված գումար", f"{distributed_total:,.2f}")

        csv_bytes = result_df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "Ներբեռնել արդյունքը CSV",
            data=csv_bytes,
            file_name="elevator_payments.csv",
            mime="text/csv",
            use_container_width=True,
        )

    except Exception as e:
        st.error(f"Սխալ՝ {e}")