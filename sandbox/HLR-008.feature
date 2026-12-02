# Library: OperatingSystem - To verify the contents of the system memory if it is mapped to a file or a specific system path for inspection.
@HLR-008
Feature: HLR-008 GPS Position Storage
  The system shall store the current GPS position in the system memory.

  @HLR-008-SC01
  Scenario: Normal GPS Update Storage
    Given the system has received a valid GPS update with latitude "34.0522", longitude "-118.2437", and altitude "100.0"
    When the system processes the GPS update
    Then the system memory contains latitude "34.0522", longitude "-118.2437", and altitude "100.0"

  @HLR-008-SC02
  Scenario: Maximum Boundary GPS Update Storage
    Given the system has received a valid GPS update with latitude "90.0", longitude "180.0", and altitude "99999.0"
    When the system processes the GPS update
    Then the system memory contains latitude "90.0", longitude "180.0", and altitude "99999.0"
