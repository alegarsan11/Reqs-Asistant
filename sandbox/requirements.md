# Requirements

## HLR-001: Waypoint Transmission

The Flight Management System shall transmit a waypoint coordinate set to the helicopter.

- **Level**: HLR
- **Rationale**: The stakeholder requested a requirement to send a waypoint to a helicopter. It is assumed that 'the system' refers to the Flight Management System and that 'sending' refers to the transmission of navigation data via a communication link.

---

## HLR-002: Waypoint Transmission

The Flight Management System shall transmit a waypoint to the helicopter.

- **Level**: HLR
- **Rationale**: The stakeholder requested a requirement for sending a waypoint to a helicopter. It is assumed that a Flight Management System (FMS) is the source of the transmission and that 'waypoint' refers to a set of navigational coordinates.

---

## HLR-003: Waypoint Transmission

The Flight Management System shall transmit a waypoint to the helicopter.

- **Level**: HLR
- **Rationale**: The stakeholder requested a requirement for sending a waypoint to a helicopter. It is assumed that a Flight Management System (FMS) is the source of the transmission and that 'waypoint' refers to a set of navigational coordinates.

---

## HLR-004: Radar-based Aircraft Identification

The system shall identify nearby aircraft using an integrated radar sensor.

- **Level**: HLR
- **Priority**: High
- **Verification method**: Test
- **Trigger**: Radar sensor detects an object
- **Rationale**: The stakeholder requested a radar to identify nearby aircraft. Assumption: 'Nearby' refers to the operational range of the radar sensor. Assumption: 'Identify' refers to the detection and classification of aircraft.

### Preconditions

- Radar sensor is integrated and powered

### Postconditions

- The system identifies the object as an aircraft

### Acceptance criteria

- The system identifies aircraft within the radar's operational range

---

## HLR-005: Radio Management

The Communication Management System shall manage the aircraft's radio communications.

- **Level**: HLR
- **Priority**: High
- **Verification method**: Test
- **Trigger**: Pilot input or system command
- **Rationale**: The stakeholder requested a requirement for 'radio handling'. Specific functional details (e.g., frequency switching, volume control, or specific modes) were not provided in the input; therefore, the requirement is defined at a high level of abstraction.

### Preconditions

- System is powered on
- Radio hardware is initialized

### Postconditions

- Radio state is updated

### Acceptance criteria

- The system successfully processes radio management commands.

---

## HLR-006: Radio Communication Management

The system shall manage radio communication functions.

- **Level**: HLR
- **Priority**: High
- **Verification method**: Test
- **Trigger**: Request to perform a radio operation
- **Rationale**: The stakeholder requested a test case for 'radio handling'. Because the input lacks specific functional details (e.g., frequency switching, power levels, or modulation), the requirement is generalized to the management of radio communication functions.

### Preconditions

- Radio hardware is initialized
- System is in operational mode

### Postconditions

- Radio state is updated
- Communication is established or maintained

### Acceptance criteria

- Radio functions execute without errors
- Radio parameters match the requested configuration

---

## HLR-007: Map Visualization

The Navigation Display System shall display a map.

- **Level**: HLR
- **Priority**: High
- **Verification method**: Test
- **Trigger**: User selects the map display mode
- **Rationale**: The stakeholder requested a requirement for map visualization. Since no specific map type, data source, or update frequency was provided, it is assumed that a general map display is required.

### Preconditions

- System is powered on
- Navigation data source is active

### Postconditions

- The map is rendered on the display

### Acceptance criteria

- The map is visible on the display unit
- The map content is updated based on the navigation data source

---

## HLR-008: GPS Position Storage

The system shall store the current GPS position in the system memory.

- **Level**: HLR
- **Priority**: High
- **Verification method**: Test
- **Trigger**: Receipt of a valid GPS position update
- **Rationale**: The stakeholder requested the ability to store the current GPS position in memory. Assumption: 'Memory' refers to the system's internal volatile or non-volatile memory accessible by the navigation software.

### Preconditions

- GPS data is received by the system
- GPS data is validated as current

### Postconditions

- The system memory is updated with the latest GPS coordinates

### Acceptance criteria

- The system memory contains the correct latitude, longitude, and altitude values from the most recent valid GPS update.

---

## HLR-009: Automated Requirement Verification

The system shall support the execution of automated requirement verification tests using the Robot Framework.

- **Level**: HLR
- **Priority**: Medium
- **Verification method**: Test
- **Trigger**: Initiation of the automated test suite
- **Rationale**: The stakeholder explicitly requested to perform tests for requirements using Robot Framework. Assumption: The target environment supports the installation and execution of the Robot Framework.

### Preconditions

- Robot Framework is installed on the test environment
- Test cases are defined and mapped to requirements

### Postconditions

- Test results are generated
- Pass/Fail status is recorded

### Acceptance criteria

- Robot Framework successfully executes the defined test suite
- A test report is produced

---

## HLR-010: Altitude Maintenance in Autopilot Mode

The Autopilot System shall maintain the aircraft's current altitude while the Autopilot Mode is active.

- **Level**: HLR
- **Priority**: High
- **Verification method**: Test
- **Trigger**: Autopilot Mode activation
- **Rationale**: The stakeholder requested a requirement to ensure the aircraft maintains its altitude during autopilot operation. It is assumed that 'current altitude' refers to the altitude at the moment the autopilot is engaged.

### Preconditions

- Autopilot Mode is engaged
- Aircraft is in flight

### Postconditions

- Aircraft altitude is maintained

### Acceptance criteria

- The aircraft altitude deviation remains within the specified tolerance limits defined in the Flight Control System Specification.

---

