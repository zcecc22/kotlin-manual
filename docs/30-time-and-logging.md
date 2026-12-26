# 30 — Time and logging

*After this chapter you can pick the right type for a moment, a date or a duration, avoid time zone bugs, and log in a way that's useful at three in the morning.*

---

## Which type

| You mean | Type | From |
|---|---|---|
| A moment, the same everywhere | `Instant` | `kotlin.time` |
| A length of time | `Duration` | `kotlin.time` |
| A calendar date | `LocalDate` | `java.time` |
| Date and time on a wall clock, no zone | `LocalDateTime` | `java.time` |
| A wall clock in a place | `ZonedDateTime` | `java.time` |
| Years, months, days | `Period` | `java.time` |

`Instant`, `Duration` and `Clock` are in Kotlin's standard library. <!-- Kotlin 2.3+ for Instant and Clock --> For calendars and formatting use the JDK's `java.time`, which is excellent. Never use `java.util.Date`, `Calendar` or `SimpleDateFormat`.

---

## Durations

```kotlin
val timeout = 90.seconds

timeout                              // => 1m 30s
timeout.inWholeMilliseconds          // => 90000
timeout + 2.hours                    // => 2h 1m 30s
timeout / 2                          // => 45s
timeout / 30.seconds                 // => 3.0
Duration.parse("1h 30m") > 1.hours   // => true
90.minutes.toComponents { h, m, _, _ -> "$h:$m" }    // => "1:30"
```

A parameter of type `Duration` can't be mistaken for seconds or milliseconds. Never write `timeoutMs: Long` in a new API.

---

## Instants and clocks

```kotlin
val start = Instant.parse("2026-03-01T12:00:00Z")

start + 36.hours                                    // => 2026-03-03T00:00:00Z
Instant.parse("2026-03-02T00:00:00Z") - start       // => 12h
Instant.fromEpochSeconds(0)                         // => 1970-01-01T00:00:00Z
```

`Clock.System.now()` gives the current moment. Pass a `Clock` into anything that needs the time, and tests can set it:

```kotlin
class Session(private val clock: Clock, private val ttl: Duration) {
    private val created = clock.now()
    val expired: Boolean get() = clock.now() - created >= ttl
}

class FakeClock(var time: Instant) : Clock { override fun now() = time }

val clock = FakeClock(start)
val session = Session(clock, ttl = 30.minutes)
session.expired              // => false
clock.time += 31.minutes
session.expired              // => true
```

### Measuring elapsed time

The system clock can jump, forwards or backwards, when it's synchronised. For measuring, use a monotonic source:

```kotlin
val mark = TimeSource.Monotonic.markNow()
val (answer, took) = measureTimedValue { (1..1000).sum() }
answer                                // => 500500
took < 1.seconds                      // => true
mark.elapsedNow() >= took             // => true
```

> ⚠️ **Gotcha:** `System.currentTimeMillis()` before and after, then subtracting, can give a negative result. It's also the wrong basis for timeouts.

---

## Dates and zones

```kotlin
val d = LocalDate.of(2026, 1, 31)

d.plusMonths(1)                                       // => 2026-02-28
d.dayOfWeek                                           // => SATURDAY
ChronoUnit.DAYS.between(d, LocalDate.of(2026, 3, 1))  // => 29
Period.between(d, LocalDate.of(2026, 3, 1))           // => P1M1D
d.with(TemporalAdjusters.next(DayOfWeek.MONDAY))      // => 2026-02-02
```

A birthday or an invoice date is a `LocalDate`. Storing it as an `Instant` shifts it by a day for part of the world.

Convert between a moment and a wall clock only with an explicit zone:

```kotlin
import kotlin.time.toJavaInstant
import kotlin.time.toKotlinInstant

val moment = Instant.parse("2026-07-01T22:30:00Z")

moment.toJavaInstant().atZone(ZoneId.of("Europe/Paris")).toLocalDate()      // => 2026-07-02
moment.toJavaInstant().atZone(ZoneId.of("America/New_York")).toLocalDate()  // => 2026-07-01

LocalDateTime.of(2026, 7, 1, 9, 0).atZone(ZoneId.of("Asia/Tokyo")).toInstant().toKotlinInstant()
// => 2026-07-01T00:00:00Z
```

> ⚠️ **Gotcha:** A day doesn't always have 24 hours. When the clocks change, "tomorrow at the same time" and "in 24 hours" differ:
>
> ```kotlin
> val before = LocalDateTime.of(2026, 3, 28, 12, 0).atZone(ZoneId.of("Europe/Paris"))
> before.plusDays(1).toLocalTime()        // => 12:00
> before.plusHours(24).toLocalTime()      // => 13:00
> ```
>
> `1.days` in Kotlin is always 24 hours. For calendar days, use `java.time` with a zone.

**Store and transmit** moments as UTC instants in ISO 8601. For an appointment in the future, store the local time *and* the zone's name, because governments change the rules.

`ZoneId.systemDefault()` depends on the machine. Ask for a zone, don't assume one.

---

## Formatting and parsing

```kotlin
val f = DateTimeFormatter.ofPattern("d MMM yyyy", Locale.UK)

d.format(f)                                    // => "31 Jan 2026"
LocalDate.parse("1 Feb 2026", f)               // => 2026-02-01
LocalDate.parse("2026-02-30")                  // Throws: DateTimeParseException
```

ISO formats need no formatter. Always pass a locale when a pattern has text in it. Formatters are immutable and thread-safe, so keep them in a `val`.

> ⚠️ **Gotcha:** In patterns, `yyyy` is the year and `YYYY` the *week-based* year, which is wrong for a few days around New Year. `MM` is the month and `mm` the minute.

---

## Logging

The stdlib has no logging. The JDK's `System.Logger` is a facade that needs no dependency, and prints to stderr by default:

```kotlin
private val log: System.Logger = System.getLogger("shop.orders")

fun ship(orderId: Int) {
    log.log(System.Logger.Level.INFO) { "shipping order=$orderId" }
}
```

The message is a lambda, so it isn't built if the level is off. Nearly all JVM libraries log through **SLF4J** instead. In a larger application, use that with Logback, and `System.Logger` output can be routed there as well.

What matters is what you write:

- **Constant text first, then values as `key=value`**: `payment failed order=17 reason=timeout`. You can search for the constant part, and extract the rest.
- **Log an error once**, where it's handled, with the exception object. Logging and rethrowing at every level gives you the same trace five times.
- **Levels:** `ERROR`, somebody has to act. `WARNING`, unexpected but handled. `INFO`, the milestones of normal operation. `DEBUG`, everything else, off in production.
- **No secrets, no personal data.** Watch out for `toString` of data classes, which prints every property:

```kotlin
data class Credentials(val user: String, val password: String) {
    override fun toString() = "Credentials(user=$user, password=***)"
}

Credentials("ada", "s3cret")      // => Credentials(user=ada, password=***)
```

In servers, log to stdout or stderr, and leave files and rotation to the platform.

> ⚠️ **Gotcha:** Context such as a request ID is often kept in a thread-local (SLF4J calls it MDC). Coroutines change threads, and so lose it. `kotlinx-coroutines-slf4j` has `MDCContext()`, which carries it along.

---

## Rules of thumb

- `Instant` for when something happened, `LocalDate` for calendar dates, `Duration` for lengths.
- Pass a `Clock` in. Never call `now()` deep inside logic.
- Measure with `TimeSource.Monotonic` or `measureTime`.
- Convert to local time at the edge, with an explicit zone.
- UTC and ISO 8601 for storage and transport.
- One log line per event, constant text first, exception attached.
