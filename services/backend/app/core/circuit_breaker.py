"""
LLM 熔断器
状态机: CLOSED → OPEN → HALF_OPEN → CLOSED
"""

from enum import Enum
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from loguru import logger


class CircuitState(Enum):
    CLOSED = "closed"           # 正常状态
    OPEN = "open"               # 熔断状态，拒绝请求
    HALF_OPEN = "half_open"     # 半开状态，探测恢复


@dataclass
class CircuitBreaker:
    """熔断器实现

    策略:
    - 连续失败 N 次 → OPEN (拒绝请求)
    - OPEN 持续 T 秒后 → HALF_OPEN (放行少量探测请求)
    - 探测成功 → CLOSED (恢复正常)
    - 探测失败 → OPEN (重新熔断)
    """
    name: str
    failure_threshold: int = 5
    recovery_timeout: int = 60        # 秒
    half_open_max: int = 3

    failure_count: int = 0
    half_open_count: int = 0
    state: CircuitState = CircuitState.CLOSED
    last_failure_time: datetime = field(default_factory=datetime.now)

    def is_available(self) -> bool:
        """检查当前是否可用"""
        if self.state == CircuitState.CLOSED:
            return True

        if self.state == CircuitState.OPEN:
            elapsed = (datetime.now() - self.last_failure_time).total_seconds()
            if elapsed > self.recovery_timeout:
                logger.info(f"🔓 熔断器 [{self.name}] OPEN → HALF_OPEN, 开始探测")
                self.state = CircuitState.HALF_OPEN
                self.half_open_count = 0
                return True
            return False

        if self.state == CircuitState.HALF_OPEN:
            return self.half_open_count < self.half_open_max

        return False

    def record_success(self):
        """记录成功"""
        if self.state == CircuitState.HALF_OPEN:
            logger.info(f"✅ 熔断器 [{self.name}] HALF_OPEN → CLOSED, 恢复正常")
        self.failure_count = 0
        self.state = CircuitState.CLOSED

    def record_failure(self):
        """记录失败"""
        self.failure_count += 1
        self.half_open_count += 1
        self.last_failure_time = datetime.now()

        if self.failure_count >= self.failure_threshold:
            logger.warning(f"🔴 熔断器 [{self.name}] → OPEN (连续失败 {self.failure_count} 次)")
            self.state = CircuitState.OPEN
        elif self.state == CircuitState.HALF_OPEN:
            logger.warning(f"⚠️ 熔断器 [{self.name}] 探测失败 → OPEN")
            self.state = CircuitState.OPEN

    @property
    def status(self) -> dict:
        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "is_available": self.is_available(),
        }
