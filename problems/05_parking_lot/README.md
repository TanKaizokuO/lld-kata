# Parking lot

## Problem

Allocate suitable parking spaces across levels and charge vehicles when they leave.

## Requirements

### Functional

- Vehicles and spots have motorcycle, compact, or large sizes. A spot must be at least as
  large as the vehicle. Level and spot IDs are unique across the lot.
- Park returns a ticket; unpark consumes an active ticket and returns a receipt. A vehicle
  cannot have two active tickets. An unsuitable/full lot and unknown tickets raise domain errors.
- Choose nearest-first (configured order) or best-fit allocation. Hourly and flat-plus-hourly
  pricing use integer minor currency units and round any partial hour up. A zero-duration
  stay has no hourly charge; the flat charge still applies.

### Non-functional

- Inject allocation, pricing, and a monotonic clock; use only the standard library.
- Concurrent park and unpark operations must not double-allocate a spot.

## Design

```mermaid
classDiagram
    ParkingLot *-- Level
    Level *-- Spot
    ParkingLot --> AllocationStrategy
    ParkingLot --> PricingStrategy
    ParkingLot --> Clock
    ParkingLot --> Ticket
    Ticket --> Vehicle
    Ticket --> Spot
    ParkingLot --> Receipt
    AllocationStrategy <|-- NearestFirst
    AllocationStrategy <|-- BestFit
    PricingStrategy <|-- HourlyPricing
    PricingStrategy <|-- FlatPlusHourlyPricing
    VehicleFactory ..> Vehicle : creates
    SpotFactory ..> Spot : creates
```

## Pattern(s) used and why

**Factory** centralizes construction of vehicles and spots. **Strategy** separates allocation
and pricing policies from the lot, allowing either to be replaced independently.

## Complexity

For S spots, parking scans the lot and selects a spot in O(S) time and O(S) temporary
space. Unparking is O(1) average time. Stored lot and ticket state is O(S).

## Concurrency notes

One lock protects the complete selection/allocation and pricing/release operations. The clock
and strategies run under that lock, so implementations should be fast and must not re-enter
the same lot. Failed clock or pricing operations leave the ticket and spot intact.

## Trade-offs

An in-memory, single-process design favors clarity over persistent storage or distributed
coordination. Nearest means configured level and spot order, not a measured distance.
Globally unique spot IDs simplify occupancy tracking. The monotonic clock's timestamps are
suitable for elapsed time, not wall-clock display or persistence across restarts.

## Extension ideas

Add reservations, accessible or EV spaces, persistent storage, and pricing based on vehicle
or spot type. For large lots, maintain indexed free spots per size rather than scanning.

## Time taken

n/a: built by an agent, not timed
