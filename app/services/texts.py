"""Matnlar uchun sana ko‘rinishi (frontend KTS.fdl bilan bir xil): “8-dekabr, seshanba”."""
MON = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"]
WD = ["", "dushanba", "seshanba", "chorshanba", "payshanba", "juma", "shanba", "yakshanba"]


def fdl(d):
    return f"{d.day}-{MON[d.month - 1]}, {WD[d.isoweekday()]}"
