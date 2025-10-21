import streamlit as st
import pandas as pd
import numpy as np

# =============================
# Constantes / Helpers
# =============================
TVA = 0.20
NUMERISATION_HT = 25.0
BAD_LOGO_HT = 15.0


def eur(x: float) -> str:
    s = f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", " ")
    return f"{s} €"


# =============================
# Modèle fournisseurs (inchangé)
# =============================
class Fournisseur:
    def __init__(self, nom, frais_livraison):
        self.nom = nom
        self.frais_livraison = frais_livraison  # dict seuil_max -> frais

    def calculer_frais_livraison(self, total_ht):
        for seuil, frais in sorted(self.frais_livraison.items()):
            if total_ht <= seuil:
                return frais
        return 0.0


fournisseurs = {
    "IMB": Fournisseur("IMB", {200: 10, 350: 18.5, 600: 27.5}),
    "SOLS": Fournisseur("SOLS", {150: 10.9, 350: 17.9, 600: 29.9}),
    "TOP": Fournisseur("TOP", {200: 9.9, 350: 18.5, 600: 27.5}),
    "MANUEL": None,
}


# =============================
# GRILLE DTF intégrée (palier inférieur)
# =============================
DTF_GRID = {
    "Quantité": np.array([5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 90, 100, 150, 200, 300, 500]),
    "PU_Coeurs": np.array([2.40, 1.40, 1.60, 1.20, 0.96, 0.80, 0.69, 0.60, 0.53, 0.70, 0.58, 0.57, 0.50, 0.47, 0.47, 0.42, 0.37, 0.34, 0.31]),
    "PU_Dos": np.array([7.00, 4.20, 4.13, 3.45, 3.36, 3.13, 3.09, 2.98, 2.96, 2.78, 2.78, 2.69, 2.83, 2.80, 2.78, 1.76, 1.93, 1.37, 1.19]),
    "PU_CoeurDos": np.array([7.00, 4.70, 4.20, 3.65, 3.56, 3.43, 3.43, 3.43, 3.18, 3.14, 3.02, 3.14, 3.13, 3.08, 3.04, 2.26, 2.26, 1.64, 1.42]),
}


# (PATCH 1A — remplace la fonction DTF existante)
def dtf_pu_floor(qty, type_logo="Coeurs"):
    """
    Retourne (PU, palier_utilisé) du palier inférieur (plus cher) pour qty.
    type_logo ∈ {"Coeurs","Dos","CoeurDos"}
    """
    qty_breaks = DTF_GRID["Quantité"]
    pu_breaks = DTF_GRID[f"PU_{type_logo}"]
    q = float(qty)
    idx_sup = np.searchsorted(qty_breaks, q, side="right")
    idx_inf = max(0, min(idx_sup - 1, len(qty_breaks) - 1))
    return float(pu_breaks[idx_inf]), int(qty_breaks[idx_inf])



# =============================
# Prix de vente / marge
# =============================
def pv_depuis_marge(cout_unit_ht: float, marge_pct: float):
    pv_ht = cout_unit_ht / (1 - marge_pct / 100)
    pv_ttc = pv_ht * (1 + TVA)
    benef_unit_ht = pv_ht - cout_unit_ht
    return pv_ht, pv_ttc, benef_unit_ht


# =============================
# UI « comme avant » + DTF multi-logos + édition finale
# =============================
st.title("Calculateur Prix Occifloc — DTF intégrée & logos multiples")

# --- Fournisseur / port ---
colF, colMan = st.columns([1, 1])
with colF:
    fournisseur = st.selectbox("Fournisseur (port seuils)", list(fournisseurs.keys()))
with colMan:
    frais_livraison_manuel = 0.0
    if fournisseur == "MANUEL":
        frais_livraison_manuel = st.number_input(
            "Port fournisseur MANUEL (HT)", min_value=0.0, value=0.0, step=0.10
        )

# --- Articles "matière" (formulaire simple) ---
st.subheader("Articles (entrées) — PU en € HT, Marge en %")
st.caption("Saisissez les quantités & PU matière ; la marge se règle par article et s’applique au PV.")

nb_articles = st.number_input(
    "Nombre d'articles différents", min_value=1, max_value=30, value=1, step=1
)

articles = []
q_total_display = 0
for i in range(nb_articles):
    st.markdown(f"**Article {i+1}**")
    q = st.number_input(
        f"Quantité — Article {i+1}", min_value=1, value=10, step=1, key=f"q_{i}"
    )
    pu = st.number_input(
        f"PU matière — Article {i+1} (€/HT)", min_value=0.0, value=5.0, step=0.10, key=f"pu_{i}"
    )
    marge_i = st.number_input(
        f"Marge — Article {i+1} (%)", min_value=1.0, max_value=100.0, value=40.0, step=1.0, key=f"m_{i}"
    )
    articles.append({"designation": f"Article {i+1}", "q": q, "pu": pu, "marge": marge_i})
    q_total_display += q

if q_total_display <= 0:
    st.warning("La somme des quantités doit être > 0.")
    st.stop()

# --- DTF intégrée, avec logos multiples (quantités séparées par type) ---
st.subheader("DTF (livraison incluse) — logos identiques par ligne")
st.caption("DTF : le PU est pris au palier inférieur pour éviter toute perte.")

# Nombre de lignes de logos par type (ex. 2 logos cœur différents)
colL1, colL2, colL3 = st.columns(3)
with colL1:
    n_lignes_coeur = st.number_input("Nbre lignes logos Cœur", min_value=0, value=0, step=1)
with colL2:
    n_lignes_dos = st.number_input("Nbre lignes logos Dos", min_value=0, value=0, step=1)
with colL3:
    n_lignes_cd = st.number_input("Nbre lignes logos Cœur+Dos", min_value=0, value=0, step=1)

# (PATCH 1B.1 — remplace les trois boucles Cœur / Dos / Cœur+Dos)
logo_rows = []
# Cœur
for i in range(n_lignes_coeur):
    q = st.number_input(f"Qté logos Cœur — ligne {i+1}", min_value=0, value=0, step=1, key=f"c_{i}")
    if q > 0:
        pu, pal = dtf_pu_floor(q, "Coeurs")
        logo_rows.append({"Libellé": f"Logo Cœur #{i+1}", "Type": "Coeurs", "Qté": q, "Palier": pal, "PU HT": pu})

# Dos
for i in range(n_lignes_dos):
    q = st.number_input(f"Qté logos Dos — ligne {i+1}", min_value=0, value=0, step=1, key=f"d_{i}")
    if q > 0:
        pu, pal = dtf_pu_floor(q, "Dos")
        logo_rows.append({"Libellé": f"Logo Dos #{i+1}", "Type": "Dos", "Qté": q, "Palier": pal, "PU HT": pu})

# Cœur+Dos
for i in range(n_lignes_cd):
    q = st.number_input(f"Qté logos Cœur+Dos — ligne {i+1}", min_value=0, value=0, step=1, key=f"cd_{i}")
    if q > 0:
        pu, pal = dtf_pu_floor(q, "CoeurDos")
        logo_rows.append({"Libellé": f"Logo Cœur+Dos #{i+1}", "Type": "Coeur+Dos", "Qté": q, "Palier": pal, "PU HT": pu})

# Total DTF (HT)
df_dtf = pd.DataFrame(logo_rows)
if not df_dtf.empty:
    df_dtf["Total HT"] = df_dtf["Qté"] * df_dtf["PU HT"]
    dtf_ht = float(df_dtf["Total HT"].sum())
else:
    dtf_ht = 0.0

with st.expander("Détail DTF"):
    if df_dtf.empty:
        st.write("Aucune ligne de logo.")
    else:
        df_show = df_dtf.copy()
        df_show["PU HT"] = df_show["PU HT"].map(eur)
        df_show["Total HT"] = (df_dtf["Qté"] * df_dtf["PU HT"]).map(eur)
        st.dataframe(df_show[["Libellé","Type","Qté","Palier","PU HT","Total HT"]],
                     hide_index=True, use_container_width=True)
        st.write(f"**DTF total HT** : {eur(dtf_ht)}")
        st.caption("Le prix est toujours pris au palier inférieur (plus cher).")


# --- Broderie (calcul auto multi-lignes) ---
st.subheader("Broderie (multi-lignes, calcul auto) — HT")
st.caption("Broderie : 30 €/h, 600 pts/min + 0,50 € par logo (paramétrable).")

# Paramètres machine (tu peux les laisser tels quels, ou les ajuster ponctuellement)
with st.expander("Paramètres machine (optionnel)"):
    brod_taux_horaire = st.number_input("Taux horaire machine + opérateur (€/h)", min_value=0.0, value=30.0, step=1.0)
    brod_cadence_ppm = st.number_input("Cadence brodeuse (points/minute)", min_value=1.0, value=600.0, step=10.0)
    brod_surcharge_logo = st.number_input("Surcharge par logo (€/HT)", min_value=0.0, value=0.50, step=0.10)

# Nombre de lignes de broderie (logos différents par points)
n_lignes_brod = st.number_input("Nombre de lignes broderie (logos différents)", min_value=0, value=0, step=1)

broderie_rows = []
total_broderie_ht = 0.0

broderie_total_minutes = 0.0


for i in range(n_lignes_brod):
    st.markdown(f"**Broderie — ligne {i+1}**")
    c1, c2 = st.columns(2)
    with c1:
        nb_logos_i = st.number_input(f"Quantité (ligne {i+1})", min_value=0, value=0, step=1, key=f"b_q_{i}")
    with c2:
        points_i = st.number_input(f"Points par logo (ligne {i+1})", min_value=0, value=0, step=100, key=f"b_pts_{i}")

    if nb_logos_i > 0 and points_i > 0:
        minutes_par_logo = points_i / brod_cadence_ppm
        heures_par_logo = minutes_par_logo / 60.0
        cout_machine_logo = brod_taux_horaire * heures_par_logo
        prix_logo = cout_machine_logo + brod_surcharge_logo
        total_ligne = nb_logos_i * prix_logo

        broderie_rows.append({
            "Ligne": i + 1,
            "Qté logos": nb_logos_i,
            "Points/logo": points_i,
            "Temps/logo (min)": minutes_par_logo,
            "Coût machine/logo (HT)": cout_machine_logo,
            "Surcharge/logo (HT)": brod_surcharge_logo,
            "Prix/logo (HT)": prix_logo,
            "Total ligne (HT)": total_ligne,
        })
        total_broderie_ht += total_ligne

# Expose la variable attendue par le reste du calculateur :
broderie_ht = float(total_broderie_ht)
for r in broderie_rows:
    broderie_total_minutes += r["Temps/logo (min)"] * r["Qté logos"]
st.session_state["broderie_total_minutes"] = broderie_total_minutes

with st.expander("Détail broderie"):
    if not broderie_rows:
        st.write("Aucune ligne de broderie saisie.")
    else:
        df_brod = pd.DataFrame(broderie_rows)
        # Affichage soigné si tu as déjà la fonction eur(x)
        if 'eur' in globals():
            for col in ["Coût machine/logo (HT)", "Surcharge/logo (HT)", "Prix/logo (HT)", "Total ligne (HT)"]:
                df_brod[col] = df_brod[col].map(eur)
        st.dataframe(df_brod, hide_index=True, use_container_width=True)
        st.write(f"**Total broderie HT** : {eur(broderie_ht) if 'eur' in globals() else round(broderie_ht,2)}")




# --- Autres coûts (forfaits) — HT (style broderie : quantité + paramètres optionnels) ---
st.subheader("Autres coûts (forfaits) — HT")
st.caption("Forfaits (PAO, numérisation, logo non conforme) : saisissez simplement les quantités.")

with st.expander("Paramètres des forfaits (optionnel)"):
    prix_num_base = st.number_input("Numérisation broderie — prix par logo (€/HT)", min_value=0.0, value=25.0, step=0.10)
    prix_logo_nc_base = st.number_input("Logo non conforme — prix par logo (€/HT)", min_value=0.0, value=15.0, step=0.10)
    prix_pao_base = st.number_input("Forfait PAO — prix unitaire (€/HT)", min_value=0.0, value=20.0, step=0.50)

c1, c2, c3 = st.columns(3)
with c1:
    nb_num_total = st.number_input("Numérisations (nb de logos)", min_value=0, value=0, step=1)
with c2:
    nb_logo_nc_total = st.number_input("Logos non conformes (nb)", min_value=0, value=0, step=1)
with c3:
    nb_pao_total = st.number_input("Forfaits PAO (nb)", min_value=0, value=0, step=1)

# Montants HT des forfaits
num_total = nb_num_total * prix_num_base
logo_nc_total = nb_logo_nc_total * prix_logo_nc_base
pao_total = nb_pao_total * prix_pao_base


# --- Calcul / Récap ---
if st.button("Calculer"):
    # pièce perdue (matière uniquement)
    q_total_eff = q_total_display + 1
    facteur_eff = q_total_eff / q_total_display

    # coût matière effectif
    cout_matiere_eff = sum(a["pu"] * (a["q"] * facteur_eff) for a in articles)

    # base pour port fournisseur : matière eff + coûts globaux DTF/Broderie/forfaits (sans marge)
    autres_globaux_ht = dtf_ht + broderie_ht + num_total + logo_nc_total + pao_total

    if fournisseur == "MANUEL":
        port_ht = frais_livraison_manuel
    else:
        port_ht = fournisseurs[fournisseur].calculer_frais_livraison(cout_matiere_eff + autres_globaux_ht)

    # Marge moyenne pondérée (poids = q affichée) pour lignes globales
    poids = sum(a["q"] for a in articles)
    marge_moy = sum(a["marge"] * a["q"] for a in articles) / max(poids, 1)

    # Lignes devis (Matière + DTF + Broderie + Forfaits + Port)
    lignes = []
    total_ht = 0.0
    total_ttc = 0.0

    # Matière par article (marge par ligne)
    for i, a in enumerate(articles, start=1):
        pv_unit_ht, pv_unit_ttc, _ = pv_depuis_marge(a["pu"], a["marge"])
        tot_ht = pv_unit_ht * a["q"]
        tot_ttc = pv_unit_ttc * a["q"]
        lignes.append({
            "Libellé": f"{a['designation']} — Matière",
            "Qté": a["q"],
            "PU HT": pv_unit_ht,
            "Total HT": tot_ht,
            "Total TTC": tot_ttc,
            "Marge %": a["marge"],
        })
        total_ht += tot_ht
        total_ttc += tot_ttc

    # Lignes globales (marge moyenne)
    def add_global(label: str, amount_ht: float, marge: float):
        """Ajoute une ligne globale si amount_ht > 0 et renvoie (pv_ht, pv_ttc) à ajouter aux totaux."""
        if amount_ht <= 0:
            return 0.0, 0.0
        pv_ht, pv_ttc, _ = pv_depuis_marge(amount_ht, marge)
        lignes.append({
            "Libellé": label,
            "Qté": 1,
            "PU HT": pv_ht,
            "Total HT": pv_ht,
            "Total TTC": pv_ttc,
            "Marge %": marge,
        })
        return pv_ht, pv_ttc

    # Ajout des lignes globales + cumul des totaux
    pv_ht_add, pv_ttc_add = add_global("DTF (total)", dtf_ht, marge_moy)
    total_ht  += pv_ht_add
    total_ttc += pv_ttc_add

    pv_ht_add, pv_ttc_add = add_global("Broderie (total)", broderie_ht, marge_moy)
    total_ht  += pv_ht_add
    total_ttc += pv_ttc_add

    pv_ht_add, pv_ttc_add = add_global("Numérisation (forfait)", num_total, marge_moy)
    total_ht  += pv_ht_add
    total_ttc += pv_ttc_add

    pv_ht_add, pv_ttc_add = add_global("Logos non conformes (forfait)", logo_nc_total, marge_moy)
    total_ht  += pv_ht_add
    total_ttc += pv_ttc_add
    
    pv_ht_add, pv_ttc_add = add_global("Forfait PAO", pao_total, marge_moy)
    total_ht  += pv_ht_add
    total_ttc += pv_ttc_add


    if port_ht > 0:
        pv_ht_add, pv_ttc_add = add_global("Port fournisseur", port_ht, marge_moy)
        total_ht  += pv_ht_add
        total_ttc += pv_ttc_add

 
 # Tableau final ÉDITABLE
#    st.subheader("Détail du devis — **éditable**")
 #   df_lines = pd.DataFrame(lignes)
  #  edited = st.data_editor(
   #     df_lines,
    #    use_container_width=True,
     #   hide_index=True,
      #  column_config={
       #     "Libellé": st.column_config.TextColumn("Libellé"),
        #    "Qté": st.column_config.NumberColumn("Qté", min_value=0, step=1),
         #   "PU HT": st.column_config.NumberColumn("PU HT", min_value=0.0, step=0.10, format="%.2f"),
          #  "Total HT": st.column_config.NumberColumn("Total HT", disabled=True, format="%.2f"),
           # "Total TTC": st.column_config.NumberColumn("Total TTC", disabled=True, format="%.2f"),
            #"Marge %": st.column_config.NumberColumn("Marge %", disabled=True, format="%.0f"),
 #       },
  #      key="editable_quote",
   # )
    
    edited = pd.DataFrame(lignes)  # garde la variable pour la suite du code

    # Recalcul Totaux après édition (Qté / PU modifiables)
    edited_calc = edited.copy()
    edited_calc["Total HT"] = edited_calc["Qté"] * edited_calc["PU HT"]
    edited_calc["Total TTC"] = edited_calc["Total HT"] * (1 + TVA)

    total_ht_final = float(edited_calc["Total HT"].sum())
    total_ttc_final = float(edited_calc["Total TTC"].sum())

 
   # Aperçu formaté
    df_show = edited_calc.copy()
    for c in ["PU HT", "Total HT", "Total TTC"]:
        df_show[c] = df_show[c].map(eur)

    st.markdown("**Aperçu formaté**")
    st.dataframe(df_show, hide_index=True, use_container_width=True)


    st.subheader("Totaux")
    st.write(f"**Total HT** : {eur(total_ht_final)}")
    st.write(f"**TVA 20%** : {eur(total_ht_final * TVA)}")
    st.write(f"**Total TTC** : {eur(total_ttc_final)}")
    

    # 1) Quantité totale d’articles (matière)
    q_total_articles = sum(a["q"] for a in articles)
    
    # 2) PV totaux DTF & Broderie (après marge, depuis 'lignes')
    pv_dtf_total = sum(l["Total HT"] for l in lignes if l["Libellé"].startswith("DTF (total)"))
    pv_brod_total = sum(l["Total HT"] for l in lignes if l["Libellé"].startswith("Broderie (total)"))
    
    # 3) Répartition simple par pièce (si pas d’articles, 0)
    dtf_par_piece  = (pv_dtf_total  / q_total_articles) if q_total_articles > 0 else 0.0
    brod_par_piece = (pv_brod_total / q_total_articles) if q_total_articles > 0 else 0.0
    
    # 4) Tableau PACK : pour chaque article, PV unitaire matière + parts DTF/Brod
    pack_rows = []
    for a in articles:
        lib = a["designation"]
        q   = a["q"]
        # Retrouver PV unitaire matière calculé (dans 'lignes')
        match = [l for l in lignes if l["Libellé"] == f"{lib} — Matière"]
        if not match:
            continue
        pv_unit_matiere = match[0]["PU HT"]
        pv_unit_pack = pv_unit_matiere + dtf_par_piece + brod_par_piece
        total_pack_ht = pv_unit_pack * q
        badge = "aucune perso" if (dtf_par_piece + brod_par_piece) == 0 else "perso incl."
        pack_rows.append({
            "Article": lib,
            "Qté": q,
            "PV unit. matière (HT)": pv_unit_matiere,
            "DTF / pièce (HT)": dtf_par_piece,
            "Broderie / pièce (HT)": brod_par_piece,
            "PV unit. PACK (HT)": pv_unit_pack,
            "Total PACK (HT)": total_pack_ht,
            "Badge": badge,
        })
    
    st.subheader("Aperçu pack par article (non éditable)")
    if pack_rows:
        df_pack = pd.DataFrame(pack_rows)
        df_pack_show = df_pack.copy()
        for c in ["PV unit. matière (HT)", "DTF / pièce (HT)", "Broderie / pièce (HT)", "PV unit. PACK (HT)", "Total PACK (HT)"]:
            df_pack_show[c] = df_pack_show[c].map(eur)
        st.dataframe(df_pack_show, hide_index=True, use_container_width=True)
    else:
        st.info("Aucun article pour calculer un pack (vérifie les quantités).")
    
    # 5) Métriques coût vs prix (€/pièce)
    st.subheader("Métriques par article — Coût vs Prix (€/pièce)")
    # (PATCH METRIQUES — bénéfices et temps broderie)

    st.subheader("Métriques par article — Bénéfices & temps")
    
    # 1) Répartition simple par pièce (prix de VENTE déjà calculé dans tes lignes globales)
    q_total_articles = sum(a["q"] for a in articles)
    
    pv_dtf_total  = sum(l["Total HT"] for l in lignes if l["Libellé"].startswith("DTF (total)"))
    pv_brod_total = sum(l["Total HT"] for l in lignes if l["Libellé"].startswith("Broderie (total)"))
    
    # Prix de vente par pièce (si pas d’articles, 0)
    dtf_pv_par_piece  = (pv_dtf_total  / q_total_articles) if q_total_articles > 0 else 0.0
    brod_pv_par_piece = (pv_brod_total / q_total_articles) if q_total_articles > 0 else 0.0
    
    # 2) Coûts d’achat par pièce (pour calculer le bénéfice)
    dtf_cost_par_piece  = (dtf_ht / q_total_articles) if q_total_articles > 0 else 0.0
    brod_cost_par_piece = (broderie_ht / q_total_articles) if q_total_articles > 0 else 0.0
    
    # 3) Métriques par article : bénéfice / pièce et bénéfice total
    cols = st.columns(max(1, min(4, len(articles))))
    for i, a in enumerate(articles):
        lib = a["designation"]
        q   = a["q"]
    
        # Retrouver PV unitaire matière (déjà margé) et coût unitaire matière
        match = [l for l in lignes if l["Libellé"] == f"{lib} — Matière"]
        if not match or q <= 0:
            continue
        pv_unit_matiere   = float(match[0]["PU HT"])
        cost_unit_matiere = float(a["pu"])
    
        # Prix pack / pièce = matière (PV) + parts DTF & Broderie (PV)
        prix_piece_pack = pv_unit_matiere + dtf_pv_par_piece + brod_pv_par_piece
        # Coût pack / pièce = coût matière + coûts DTF & Broderie (coûts)
        cout_piece_pack = cost_unit_matiere + dtf_cost_par_piece + brod_cost_par_piece
    
        benef_par_piece = prix_piece_pack - cout_piece_pack
        benef_total     = benef_par_piece * q
    
        with cols[i % len(cols)]:
            st.metric(
                label=lib,
                value=f"{benef_par_piece:.2f} € / pièce",
                delta=f"{benef_total:.2f} € total",
                help=f"Prix/pièce: {prix_piece_pack:.2f} € • Coût/pièce: {cout_piece_pack:.2f} €"
            )
    
    # 4) Temps total de broderie (affiché en h et min)
    total_minutes = float(st.session_state.get("broderie_total_minutes", 0.0))
    total_hours = total_minutes / 60.0
    
    # Petite rangée dédiée au temps broderie
    c_time, = st.columns(1)
    with c_time:
        # La flèche verte s'affiche sur delta positif : on met le delta en minutes (positif) pour garder le style
        st.metric(
            label="Temps broderie total",
            value=f"{total_hours:.2f} h",
            delta=f"{total_minutes:.0f} min",
            help="Somme des temps par ligne (points/minute et taux horaires paramétrables)."
        )


with st.expander("📝 Aide rédaction devis (copier-coller)"):
    st.markdown("Copiez/collez ces libellés dans vos lignes de devis :")
    st.code("Forfait PAO : Contrôle de vos fichiers d'impression ; mise au format ; contrôle des finesses selon la technique et le support ; réalisation des BAT à partir des fichiers vectorisés fournis (3 modifications maximum).", language=None)
    st.code("Numérisation broderie : Création du programme de broderie à partir de vos fichiers fournis (par logo).", language=None)
    st.code("Logo non conforme : Retouche/Vectorisation du fichier pour garantir une sortie qualitative (forfait par logo).", language=None)
    st.code("DTF : Impression DTF (livraison incluse) selon la quantité et le format du visuel.", language=None)
    st.code("Port fournisseur : Frais de transport fournisseur liés à la commande.", language=None)

