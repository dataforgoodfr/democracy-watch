-- Contrôle commun, non bloquant : titres de dossiers en double.
INSERT INTO CHECKS
SELECT
    'dossiers_titre_en_double' AS CONTROLE
    , count(1) - count(DISTINCT TITRE) AS NB
FROM DOSSIERS
HAVING count(1) > count(DISTINCT TITRE);
