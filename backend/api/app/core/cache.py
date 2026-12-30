"""Cache des réponses en mémoire du processus, avec durée de vie courte.

Les données ne changent qu'à la publication du lac par la pipeline, que l'API ne voit pas :
la durée de vie borne le retard. Les erreurs (503…) lèvent une exception et ne sont donc jamais
conservées ; les résultats vides ou absents non plus (ils peuvent apparaître à la publication).
"""

from collections import OrderedDict
from collections.abc import Callable, Hashable
from threading import Lock
from time import monotonic
from typing import Any

# Les référentiels (organes, groupes) changent rarement : durée de vie multipliée.
LONG_FACTOR = 10


class ResponseCache:
    def __init__(self, ttl: float = 0.0, size: int = 1000) -> None:
        self.configure(ttl, size)

    def configure(self, ttl: float, size: int) -> None:
        """Vide le cache et fixe sa durée de vie (secondes ; 0 le désactive) et sa taille."""
        self.ttl = ttl
        self.size = size
        self._items: OrderedDict[Hashable, tuple[float, Any]] = OrderedDict()
        self._lock = Lock()

    @property
    def enabled(self) -> bool:
        return self.ttl > 0 and self.size > 0

    def fetch[T](
        self,
        key: Hashable,
        compute: Callable[[], T],
        *,
        long: bool = False,
        keep: Callable[[T], bool] = lambda value: value is not None,
    ) -> T:
        """Valeur en cache pour `key`, sinon `compute()` ; conservée si `keep(valeur)`."""
        if not self.enabled:
            return compute()
        now = monotonic()
        with self._lock:
            hit = self._items.get(key)
            if hit is not None and hit[0] > now:
                self._items.move_to_end(key)
                return hit[1]
        value = compute()
        if keep(value):
            expires = now + self.ttl * (LONG_FACTOR if long else 1)
            with self._lock:
                self._items[key] = (expires, value)
                self._items.move_to_end(key)
                while len(self._items) > self.size:
                    self._items.popitem(last=False)
        return value


RESPONSES = ResponseCache()
