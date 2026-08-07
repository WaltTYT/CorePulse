import abc


class MetricsCollector(abc.ABC):
    """统一采集接口，所有采集器应实现 collect() 并优雅降级。"""

    name: str = "base"

    @abc.abstractmethod
    def collect(self) -> object:
        raise NotImplementedError

    def available(self) -> bool:
        return True