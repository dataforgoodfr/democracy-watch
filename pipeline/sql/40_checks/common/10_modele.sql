-- Contrôles communs, non bloquants : macro controles() du modèle.
INSERT INTO CHECKS SELECT
CONTROLE
, NB
FROM controles()
WHERE NB > 0;
