# Library: Process - To execute and monitor the flight dynamics simulator or the flight control software binary.
# Library: Collections - To store and iterate through altitude telemetry data points to verify they remain within tolerance limits.
@HLR-010
Feature: HLR-010 Altitude Maintenance in Autopilot Mode
  The Autopilot System shall maintain the aircraft's current altitude while the Autopilot Mode is active.

  @HLR-010-SC01
  Scenario: Maintain Altitude - Normal Operation
    Given the aircraft is in flight at an altitude of 30,000 feet
    And the Autopilot Mode is engaged
    When the Autopilot System is active
    Then the aircraft altitude is equal to 30,000 feet within the specified tolerance

  @HLR-010-SC02
  Scenario: Maintain Altitude - Robustness (External Disturbance)
    Given the aircraft is in flight at an altitude of 30,000 feet
    And the Autopilot Mode is engaged
    When a vertical wind gust of 150 feet is applied to the aircraft
    Then the aircraft altitude deviation is less than the tolerance limit defined in the Flight Control System Specification

  @HLR-010-SC03
  Scenario: Maintain Altitude - Robustness (Maximum Tolerance Boundary)
    Given the aircraft is in flight at an altitude of 30,000 feet
    And the Autopilot Mode is engaged
    When the aircraft experiences a maximum allowable altitude deviation
    Then the aircraft altitude deviation is equal to or less than the tolerance limit defined in the Flight Control System Specification
