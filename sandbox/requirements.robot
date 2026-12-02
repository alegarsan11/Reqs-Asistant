*** Settings ***
Documentation    Generated requirements suite

*** Test Cases ***
HLR-001 Waypoint Transmission
    [Documentation]    The Flight Management System shall transmit a waypoint coordinate set to the helicopter.
    [Tags]    HLR-001
    Skip    Not implemented yet

HLR-002 Waypoint Transmission
    [Documentation]    The Flight Management System shall transmit a waypoint to the helicopter.
    [Tags]    HLR-002
    Skip    Not implemented yet

HLR-003 Waypoint Transmission
    [Documentation]    The Flight Management System shall transmit a waypoint to the helicopter.
    [Tags]    HLR-003
    Skip    Not implemented yet

HLR-004 Radar-based Aircraft Identification
    [Documentation]    The system shall identify nearby aircraft using an integrated radar sensor.
    ...    Precondition: Radar sensor is integrated and powered
    ...    Trigger: Radar sensor detects an object
    ...    Postcondition: The system identifies the object as an aircraft
    ...    Acceptance: The system identifies aircraft within the radar's operational range
    [Tags]    HLR-004
    Skip    Not implemented yet

HLR-005 Radio Management
    [Documentation]    The Communication Management System shall manage the aircraft's radio communications.
    ...    Precondition: System is powered on
    ...    Precondition: Radio hardware is initialized
    ...    Trigger: Pilot input or system command
    ...    Postcondition: Radio state is updated
    ...    Acceptance: The system successfully processes radio management commands.
    [Tags]    HLR-005
    Skip    Not implemented yet

HLR-006 Radio Communication Management
    [Documentation]    The system shall manage radio communication functions.
    ...    Precondition: Radio hardware is initialized
    ...    Precondition: System is in operational mode
    ...    Trigger: Request to perform a radio operation
    ...    Postcondition: Radio state is updated
    ...    Postcondition: Communication is established or maintained
    ...    Acceptance: Radio functions execute without errors
    ...    Acceptance: Radio parameters match the requested configuration
    [Tags]    HLR-006
    Skip    Not implemented yet

HLR-007 Map Visualization
    [Documentation]    The Navigation Display System shall display a map.
    ...    Precondition: System is powered on
    ...    Precondition: Navigation data source is active
    ...    Trigger: User selects the map display mode
    ...    Postcondition: The map is rendered on the display
    ...    Acceptance: The map is visible on the display unit
    ...    Acceptance: The map content is updated based on the navigation data source
    [Tags]    HLR-007
    Skip    Not implemented yet

HLR-008 GPS Position Storage
    [Documentation]    The system shall store the current GPS position in the system memory.
    ...    Precondition: GPS data is received by the system
    ...    Precondition: GPS data is validated as current
    ...    Trigger: Receipt of a valid GPS position update
    ...    Postcondition: The system memory is updated with the latest GPS coordinates
    ...    Acceptance: The system memory contains the correct latitude, longitude, and altitude values from the most recent valid GPS update.
    [Tags]    HLR-008
    Skip    Not implemented yet

HLR-009 Automated Requirement Verification
    [Documentation]    The system shall support the execution of automated requirement verification tests using the Robot Framework.
    ...    Precondition: Robot Framework is installed on the test environment
    ...    Precondition: Test cases are defined and mapped to requirements
    ...    Trigger: Initiation of the automated test suite
    ...    Postcondition: Test results are generated
    ...    Postcondition: Pass/Fail status is recorded
    ...    Acceptance: Robot Framework successfully executes the defined test suite
    ...    Acceptance: A test report is produced
    [Tags]    HLR-009
    Skip    Not implemented yet

HLR-010 Altitude Maintenance in Autopilot Mode
    [Documentation]    The Autopilot System shall maintain the aircraft's current altitude while the Autopilot Mode is active.
    ...    Precondition: Autopilot Mode is engaged
    ...    Precondition: Aircraft is in flight
    ...    Trigger: Autopilot Mode activation
    ...    Postcondition: Aircraft altitude is maintained
    ...    Acceptance: The aircraft altitude deviation remains within the specified tolerance limits defined in the Flight Control System Specification.
    [Tags]    HLR-010
    Skip    Not implemented yet

