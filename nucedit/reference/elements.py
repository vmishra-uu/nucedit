"""Element symbols indexed by Z (index 0 = neutron placeholder)."""

SYMBOLS = ("n H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn "
           "Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr "
           "Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra "
           "Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og").split()


def zaid_to_name(text: str) -> str | None:
    """Decode MCNP/Serpent ZAIDs ('92235.80c', '8016', '922350' ZAI) into 'U-235'."""
    import re
    m = re.fullmatch(r"(\d{1,7})(?:\.(\d{2,3})([a-zA-Z]))?", text)
    if not m:
        return None
    num = m.group(1)
    lib = m.group(2)
    n = int(num)
    if lib is None and len(num) >= 5 and len(num) <= 7 and n % 10 in (0, 1, 2) and n >= 10010:
        # ZAI (Serpent decay / SOURCES): ZZAAAI
        z, a, i = n // 10000, (n // 10) % 1000, n % 10
        if 0 < z < len(SYMBOLS) and (z <= a <= 2.6 * z + 10 or a == 0):
            return f"{SYMBOLS[z]}-{a if a else 'nat'}{'m' * i if i else ''}"
    z, a = n // 1000, n % 1000
    if 0 < z < len(SYMBOLS):
        meta = ""
        if a > 300 and z > 0:  # MCNP metastable convention A + 300 + 100*m
            a, meta = a - 400 if a > 400 else a - 300, "m"
        name = f"{SYMBOLS[z]}-{a if a else 'nat'}{meta}"
        if lib:
            name += f"  (library .{lib}{m.group(3)})"
        return name
    return None
