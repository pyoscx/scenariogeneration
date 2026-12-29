Scenariogeneration is a python package created for easy creation and generation of the ASAM open standards: OpenSCENARIO and OpenDRIVE.

The package can be found on [pypi](https://pypi.org/project/scenariogeneration/), and the source-code on [github](https://github.com/pyoscx/scenariogeneration).

This user guide is ment for the package itself, not OpenSCENARIO nor OpenDRIVE, for more in depth documentation about the standards, please visit [ASAM](https://www.asam.net).

Please note that this is not an official implementation of either OpenSCENARIO or OpenDRIVE.

# Introduction

The package consists of the two main modules, __xosc__ (OpenSCENARIO), and __xodr__ (OpenDRIVE), together with some support functionality for auto generation with parametrization (ScenarioGenerator) as well as easy viewing with [esmini](https://github.com/esmini/esmini).

For detailed information about the packages please see the [documentation](scenariogeneration/index.html) page, where the submodules are described.

For more indepth exampels, please see the [exampels](examples/index.html) page. The exampels can also be found on the [github](https://github.com/pyoscx/scenariogeneration/tree/main/examples) page.

For more detailed view of the new updates, please see the [release notes](https://github.com/pyoscx/scenariogeneration/blob/main/release_notes.md)

# The modules


## xosc

The __xosc__ module handles the parts related to OpenSCENARIO, and covers all of OpenSCENARIO V 1.0.0 and most of OpenSCENARIO V 1.1.0 and OpenSCENARIO V 1.2.0. The module is a xml file generator which allows the user to easily generate a full OpenSCENARIO hierarchy without the need of explicity define all the levels of abstraction (if not needed). This has led to a couple of name changes compared to the standard (mostly adding Absolute or Relative to the name), in the description of the class, the OpenSCENARIO references are written for reference.

The idea with this module is to create easy access to the elements of OpenSCENARIO without having to expose the user to all the xml levels that does not carry any vital information for the user. Hence, some of the xml-elements that build up OpenSCENARIO are never seen in the class structure but compressed to a level where the user can set the required data.

The module can generate xmls of both V1.0.0, V1.1.0 and V1.2.0 of OpenSCENARIO.

In general the __xosc__ module does not contain many "smart" functionalities (except some default values), but the user can build up the scenario based on the classes available.

### Automatic generation of Story, Act, and ManeuverGroup

One of the few functionalities of the __xosc__ module is for simple scenario generation and to create the __StoryBoard__.

In short the __StoryBoard__, consists of alot of layers from the Story, down to the Actions and Triggers.
For simple scenarios the multiple top level layers (like Story, Act or ManeuverGroup) are not needed, hence the __StoryBoard__ has multiple ways of adding sub-classes (add_story, add_act, add_maneuvergroup, add_maneuver) and will generate the top levels to make the xml correct.

__WARNING:__ Do not use more than one of these calls (except add_story), because each call will create a new story, and this in most cases are not what a user would like.

### Generate different versions of OpenSCENARIO
As of scenariogeneration V0.5.0, it is possible to generate different versions of the resulting OpenSCENARIO xml.
This feature is enabled by one simple input to the Scenario class as:
```python
sce = Scenario(... , osc_minor_version=0)
```
The default is 2 (V1.2.0), but with this V1.0.0 OpenSCENARIO xmls can be generated.

The V1.2.0 will remove the depricated attributes, and have a pure V1.2.0 xml. If version specific elements are used together with the wrong version, a __OpenSCENARIOVersionError__ will be raised.

NOTE: When a new versions of the standards are introduced, some interfaces might change, please see the [release notes](https://github.com/pyoscx/scenariogeneration/blob/main/release_notes.md) for more info.

### Parsing an .xosc file and get the Python object back
As of scenariogeneration V0.7.0, the __xosc__ module supports parsing an existing .xosc file.
This enables modifying already exisisting xosc files, eg. from a Scenario editor.

```python
scenario = ParseOpenScenario('my_non_python_made_scenario.xosc')
```

__ParseOpenScenario__ can read all types of OpenSCENARIO files (Scenario, Catalog and ParameterValueDistribution), and will return the Object related to that file type.

__NOTE:__ more layers of classes are added in some cases, that the user don't usually see/use. Eg. the __ValueTrigger__ and __EntityTrigger__ will never be returned, but a __Trigger__ and __ConditionGroup__ will always be present. Same for the __StoryBoard__ that will contain all hierarcies from __Story__ down to Actions.

### Example usage of parsing and OpenSCENARIO versions

Sometimes you might recive a _.xosc_ file that is in a newer version than what your simulator needs, for this the _xosc_ module can be used to convert (if possible), to a older version like this:

```python
from scenariogeneration import xosc

scenario = xosc.ParseOpenScenario("multiple_maneuvers_1.xosc")

scenario.header.setVersion(minor=0)

scenario.write_xml("multiple_maneuvers_0.xosc")
```

## xodr

The xodr module handles the part related to OpenDRIVE, and does not (as of now) have a full coverage of the standard, please see [coverage](https://github.com/pyoscx/scenariogeneration/blob/main/xodr_coverage.txt) for more information.

The __xodr__ module is also a xml generator, similar to the __xosc__ module. However, since OpenDRIVE is more complicated to create a functional road-network, it includes a number of automation algorithms which allow the user to easily generate a correct OpenDRIVE hierarchy. As a matter of fact, the OpenDRIVE standard contains many geometrical dependencies, indexing, and complex structures, that to create the xml directly is quite cumbersome. Hence, it is highly recommended to use the automations and "generators" included in the package. In the examples, both "generator" level ([full_junction](examples/xodr/full_junction.html), [highway_example](examples/xodr/highway_example.html), and [simple_road_with_objects](examples/xodr/simple_road_with_objects.html)) and low level examples (as [junction_trippel_twoway](examples/xodr/junction_trippel_twoway.html), [multiple_geometries_one_road](examples/xodr/multiple_geometries_one_road.html) and [road_merge_w_lane_merge](exampels/xodr/road_merge_w_lane_merge.html) ) are presented.

### Automatic calculation of geometries and links

The most important automation functionality is the *adjust_roads_and_lanes* method of the *OpenDRIVE* class, which does two main things:

1. **Patch all Geometries and Roads Together** This is done on two levels: the "RoadNetwork" level and the "PlanView" level. At the PlanView level all geometries of a road are patched together creating one continuous road, based at its start point. At the RoadNetwork level the roads are placed relative to each other, which is only possible if the "predecessor/successor" attributes of the roads have been set (directly, or by a junction or a JunctionCreator). See the [highway_example](examples/xodr/highway_example.html) for an example showing how to work on the RoadNetwork level and [multiple_geometries_one_road](examples/xodr/multiple_geometries_one_road.html) for the PlanView level.

2. **Create Lane Linking** At this step the algorithm tries to link the lanes between roads. Normally this requires the same number of lanes in the connecting roads, but if the roads have a different amount of lanes, (should only be done in a junction!), the algorithm handles this case by adding offsets when defining the predecessor/successor attributes (see example: [highway_example](examples/xodr/highway_example.html), or [direct_junction_exit](examples/xodr/direct_junction_exit.html))

The placement of the roads (*adjust_startpoints*, called by *adjust_roads_and_lanes*) works like this:

1. All roads with a manually set start point (*set_start_point* on the PlanView) are placed first. If no road has one, the first normal road (not a connecting road, and not an AdjustablePlanview) added to the *OpenDrive* is placed at (0,0,0).
2. Every other road is placed from a neighbor that is already placed, and in turn places its own neighbors, until all roads are placed. A neighbor can be a road link, a connecting road of a common junction, or a road of a direct junction. The road is put where the neighbor ends (or starts), with the heading turned if the roads meet head on (end to end, or start to start).
3. If the neighbors do not have their lanes aligned, the road is moved sideways by the widths of the lanes that are skipped:
    - *lane_offset* on a predecessor/successor (e.g. a connecting road in a junction that starts at the second lane of a road). A negative offset is on the right side of the road that has the offset, at both its start and its end.
    - direct junctions, where the roads are aligned on the lanes that continue (e.g. a highway exit).
    
    The widths are taken where the roads meet, so lanes changing width along a road are handled.
4. A road with an AdjustablePlanview is created once a road is placed on both of its sides (see below).
5. Finally every pair of linked roads is checked, and a warning is given for each pair that does not meet (position or heading). This happens for example if the roads form a loop that does not close, or if two linked roads both have a manually set start point.

An error (*UndefinedRoadNetwork*) is raised if some roads cannot be reached from a placed road; if the network has several parts that are not connected, each part needs a road with a start point. *MixingDrivingDirection* is raised if the links of two roads contradict each other.

__NOTE:__ *adjust_roads_and_lanes* will assume that the heading is continuous between different geometries and roads.

Some functionality for different lane widths is automated, examples of this can be seen in [road_with_changing_lane_width](examples/xodr/road_with_changing_lane_width.html), or [junction_with_varying_lane_widths](examples/xodr/junction_with_varying_lane_widths.html))

#### AdjustablePlanview

When a complex geometry needs to be put together in a loop, it might be very difficult to determine the exact geometry of one of the geometries (especially if any geometry contains a Spiral). For this purpose the AdjustablePlanview is implemented and can be used (via pyclothoids) to create a nice road connecting two other roads.

The road is created when a neighbor on each side is placed. Both sides can be a road link or a junction (common or direct); for a junction, the first placed road reached through it is used. The lanes come from the lane definitions given to the AdjustablePlanview, or else from the two neighbors (with a lane merge or split if they have different numbers of lanes).

An example of this can be seen in [adjustable_planview](exampels/xodr/adjustable_planview.html)

### Automatic adjustment of roadmarks
When patching a number of roads together, either directly or via junctions, the roadmarks (if of type broken) has to be adjusted in order to have roadmarks with the same distance. This can be done with the *adjust_roadmarks* method.

A broken line continues a line of a neighboring road (or lanesection) if they lie on the same lane boundary and have the same length and space. The types handled are broken, broken_broken, solid_broken and broken_solid; lanes with several roadmarks along the road are left as they are. The pattern is continued by setting a new *soffset* on the line, and if a mark is cut at the start of a lanesection an explicit line is added for the part of the mark that is missing.

The order is:

1. The first normal road added to the *OpenDrive* starts with a mark at its start.
2. After that one road at a time is adjusted, continuing the lines of an adjusted neighbor, in this order of preference:
    1. a normal road next to an adjusted normal road (road links and direct junctions),
    2. a connecting road of a common junction,
    3. a normal road that is only reached through a junction.

    This way a pattern breaks inside a junction rather than along a road.
3. Parts of the network that are not connected to the first road start the same way as the first road.

A broken line has only one free parameter (where its pattern starts), so a road can only continue its neighbors at one end. If the roads form a loop, the road closing the loop may not match at its other end; a warning is given for every such road.

__NOTE:__ All roads has to be fixed (using *adjust_roads_and_lanes*) before the roadmarks can be adjusted.

### Automatic creation of elevations
If some roads has a defined elevation or superelevation profile, the rest can be automaically be calculated based on the ones that have an elevation. This is done by first calculating superelevation and after that elevations (since superelevations might give rise to elevations). This is enabled by the method *adjust_elevations*.

__NOTE:__ All roads has to be fixed (using *adjust_roads_and_lanes*) before the elevations can be adjusted.

Roads that already have an elevation or superelevation keep it. The other roads are adjusted one at a time, in this order of preference:

1. a normal road with adjusted neighbors on both sides,
2. a normal road with an adjusted neighbor on one side,
3. a connecting road with adjusted neighbors on both sides,
4. a connecting road with an adjusted neighbor on one side.

A road with neighbors on both sides gets a profile fitted to both (matching height and slope); a road with a neighbor on one side only continues that side (a straight line for elevation, a constant for superelevation). Since normal roads go first, connecting roads are fitted between their incoming roads. Lateral offsets in junctions are taken into account: a road placed beside the reference line of its neighbor gets the height of the neighbor's surface at that point (from the neighbor's elevation, superelevation and the offset).

If no road has an elevation, but some road has a superelevation and two connected roads are laterally offset, the first normal road gets a zero elevation to start from.

A warning is given for roads that could not be adjusted, and for roads whose profile cannot match all their neighbors (e.g. a road with two neighbors on the same side that already have different elevations).

__NOTE:__ For common junctions the result is still an approximation, a connecting road only follows its own reference line, so please set the elevation in your crossings beforehand if the crossing roads are not flat. (This is solved in OpenDRIVE 1.8 but not implemented in scenariogeneration)

An example of elevation automation can be seen in [super_elevation_automation_example](exampels/xodr/super_elevation_automation_example.html)

### Generators
For most simple roads, the generators that are provided in the __xodr__ module can be used. These most often will generate the roads that can build up the network and then the user can just "patch" them together with the "successor/predecessor" attributes (see [highway_example](examples/xodr/highway_example.html))

#### create_road
The *create_road* function is very useful to create rather simple roads with either fixed amount of lanes or simple lane-merge/splits.
Some example usage of this can be seen in [highway_example](examples/xodr/highway_example.html).

#### create_3cloths
The *create_3cloths* function creates a smooth curve based on 3 consecutive spiral geoemtries (using [pyclothoids](https://github.com/phillipd94/pyclothoids))

#### LaneDef
LaneDef is a helper class that enables simple lane merge/split roads to be created. LaneDef can also be used to define different widths of lanes, aswell as lane widths changing. The LaneDefs definition can be used together with the create_road generator (see [highway_example_with_merge_and_split](examples/xodr/highway_example_with_merge_and_split.html), and [full_junction_with_LaneDef](examples/xodr/full_junction_with_LaneDef.html)).

__NOTE:__ At present, the LaneDef on both right and left side has to coincide in the s-direction.

### JunctionCreators

Since version 0.8.0 the xodr module contains JunctionCreators: the *CommonJunctionCreator* and the *DirectJunctionCreator*, and later the *RoundaboutCreator*. The JunctionCreators replaces the create_junction, create_direct_junction, and create_junction_roads, which had some limmitations when it came to create custom junctions.

#### CommonJunctionCreator
The *CommonJunctionCreator* is the class that helps the user to create the *common* junctions in OpenDRIVE, this is done in two steps: (1) adding the road to connect to the junction and its position, (2) adding connections between roads and optionally lanes.

First of all, the roads needs a predecessor or successor pointing to the junction. This can be done in two different ways: (1) with the *add_successor/add_predecessor*, or (2) with the *add_incoming_road* functions in the junction creator.

When adding a road to the junction two functions are available, *add_incoming_road_cartesian_geometry* and *add_incoming_road_circular_geometry*, both uses a local coordinate system for that junciton that will help to connect the roads together.
- The *add_incoming_road_cartesian_geometry* uses a *x-y* coordinate system with an arbitrary origin, the incomming road is added with an *x-y-h* input, where *h* is the heading of the road __into__ the junction.

![Cartesian](https://github.com/pyoscx/scenariogeneration/blob/main/docu/cartesian.png?raw=true "Cartesian geometry")

- The *add_incoming_road_circular_geometry* uses a *r-h* coordinate system where the origin is in the middle of the junction and *r* is the radius and *h* the heading from the center where to connect the road.


![Circular](https://github.com/pyoscx/scenariogeneration/blob/main/docu/circular.png?raw=true "Circular geometry")




An example can be seen below:
```python
from scenariogeneration import xodr

road1 = xodr.create_road(xodr.Line(100), id=1, left_lanes=2, right_lanes=2)
road2 = xodr.create_road(xodr.Line(100), id=2, left_lanes=1, right_lanes=1)
road3 = xodr.create_road(xodr.Line(100), id=3, left_lanes=2, right_lanes=2)

junction_creator = xodr.CommonJunctionCreator(id = 100, name='my_junction')

junction_creator.add_incoming_road_cartesian_geometry(road1,
            x = 0,
            y = 0,
            heading=0,
            road_connection='successor')

junction_creator.add_incoming_road_cartesian_geometry(road2,
            x = 50,
            y = 50,
            heading=3.1415*3/2,
            road_connection='predecessor')

junction_creator.add_incoming_road_cartesian_geometry(road3,
            x = 100,
            y = 0,
            heading=-3.1415,
            road_connection='predecessor')

```

With all the roads added to the junction, connections can be added using the *add_connection* method. The minimum input of the *add_connection* method is the road ids (in the example above 1 and 2). This will generate a connecting road with the minimum equal number of lanes between the two roads (in the example above a road with one left and one right lanes). And simultaneously create the entries in the _junction_ element.

In some cases only some lanes should be connected between two roads, then the optional parameters to the *add_connection* method can be used, specifying the lanes that should be connected. This will generate a connecting road just between those two lanes.

Continuing the example above:

```python
junction_creator.add_connection(road_one_id = 1,
                                road_two_id = 3)

junction_creator.add_connection(road_one_id = 1,
                                road_two_id = 2,
                                lane_one_id = 2,
                                lane_two_id = 1)

junction_creator.add_connection(road_one_id = 2,
                                road_two_id = 3,
                                lane_one_id = -1,
                                lane_two_id = 2)

```

Finally the roads and junction have to be added to the *OpenDrive* object, and for simplicity, the *add_junction_creator* can be used.
The final part of the example will look like this


```python
odr = xodr.OpenDrive('myroad')

odr.add_road(road1)
odr.add_road(road2)
odr.add_road(road3)

odr.add_junction_creator(junction_creator)
odr.adjust_roads_and_lanes()

```
#### DirectJunctionCreator

To create *direct* type of junctions, the DirectJunctionCreator can be used. Since a *DirectJunction* has no need to generate roads in the junction, no geometrical description is needed. For each road connected to the *DirectJunction*, the successor/predecessor has to be added with the add_successor/add_predecessor methods.
An example can be se below:



```python
from scenariogeneration import xodr
junction_id = 100
direct_junction = xodr.DirectJunctionCreator(junction_id,'my_direct_junction')

first_road = xodr.create_road([xodr.Line(300)],
            id= 1,
            left_lanes=3,
            right_lanes=4)

continuation_road = xodr.create_road([xodr.Line(300)],
            id= 2,
            left_lanes=3,
            right_lanes=3)

off_ramp = xodr.create_road([xodr.Spiral(-0.00001,-0.02,length=150)],
            id= 3,
            left_lanes=0,
            right_lanes=1)

first_road.add_successor(xodr.ElementType.junction, junction_id)
continuation_road.add_predecessor(xodr.ElementType.junction, junction_id)
off_ramp.add_predecessor(xodr.ElementType.junction, junction_id)
```

To create the connections in the *DirectJunction* the *add_connection* method is used, taking the road objects as inputs. To connect only certain lanes, the optional inputs *incoming_lane_id* and *linked_lane_id* parameters.

An example (continuation of the example above):

```python
direct_junction.add_connection(
            incoming_road = first_road,
            linked_road = continuation_road)
direct_junction.add_connection(
            incoming_road = first_road,
            linked_road = off_ramp,
            incoming_lane_id=-4,
            linked_lane_id = -1)
```
and finally adding the roads to opendrive:

```python
odr = xodr.OpenDrive('myroad')

odr.add_road(road1)
odr.add_road(road2)
odr.add_road(road3)

odr.add_junction_creator(junction_creator)
odr.adjust_roads_and_lanes()

```

#### RoundaboutCreator

The *RoundaboutCreator* creates a roundabout the way the OpenDRIVE standard describes it: every road connected to the roundabout gets its own *common* junction, the parts of the ring between these junctions are normal roads, and all the junctions are put in a *junctionGroup* of type *roundabout*. Each junction holds three kinds of connecting roads:
- the ring through the junction, one road with all lanes of the ring,
- the entry, from the lanes of the road driving towards the roundabout to the outer lanes of the ring,
- the exit, from the outer lanes of the ring to the lanes of the road driving away from it.

The ring is one way. With right hand traffic (default) it is driven counter-clockwise and its lanes are right lanes, with left hand traffic (*rule=xodr.TrafficRule.LHT*) it is driven clockwise and its lanes are left lanes. In both cases the reference line of the ring is its inner edge. The roads connected to a left hand roundabout have to be left hand traffic as well (*create_road* has a *rule* parameter for this).

The roundabout is defined by its outer *radius*, the number of *lanes* and their *lane_width*. The IDs are all based on *startnum*: the junctions get the IDs *startnum*, *startnum + 1*, ... in the order the roads are added, and all roads created by the roundabout get the IDs after these.

```python
from scenariogeneration import xodr
import numpy as np

roundabout = xodr.RoundaboutCreator(
            id = 1,
            name = 'my_roundabout',
            radius = 30,
            lanes = 2,
            startnum = 100)
```

The roads are added with *add_incoming_road*, similar to the *add_incoming_road_circular_geometry* of the *CommonJunctionCreator*: the road is placed in a local coordinate system with the center of the roundabout in the origin, on the line from the center with the given *angle*, pointing towards the center. The *road_connection* tells if the road connects to the roundabout with its end ('successor') or its start ('predecessor'). The *clearance* is the distance from the outer edge of the ring to the end of the road (default 10 m), and decides how long the entry and exit are; the entry and exit together take up an arc of the ring as long as the width of the road plus two times the clearance, so roads placed too close to each other will raise an error.

```python
road1 = xodr.create_road(xodr.Line(100), id=1, left_lanes=2, right_lanes=2)
road2 = xodr.create_road(xodr.Line(100), id=2, left_lanes=1, right_lanes=1)
road3 = xodr.create_road(xodr.Line(100), id=3, left_lanes=2, right_lanes=2)

roundabout.add_incoming_road(road1, angle = np.pi, road_connection = 'successor')
roundabout.add_incoming_road(road2, angle = np.pi/2, road_connection = 'predecessor', clearance = 5)
roundabout.add_incoming_road(road3, angle = 0, road_connection = 'predecessor')
```

No connections have to be added by the user. The driving lanes next to the center lane of each road are connected to the ring, paired from the outside of the ring so the entries (and exits) don't cross: the lane farthest from the center lane of the road gets the outermost lane of the ring. If a road has more lanes than the ring, only as many lanes as the ring has are connected.

Finally the roads are added to the *OpenDrive* object, and the roundabout with *add_junction_creator*, which creates the roundabout (it can also be created before with the *create* method) and adds its roads, junctions and junction group.

```python
odr = xodr.OpenDrive('myroad')

odr.add_road(road1)
odr.add_road(road2)
odr.add_road(road3)

odr.add_junction_creator(roundabout)
odr.adjust_roads_and_lanes()
```

As for the *CommonJunctionCreator*, a constant elevation of the roundabout can be set with *add_constant_elevation*. A complete example can be found in [roundabout_creator](examples/xodr/roundabout_creator.html).

## ScenarioGenerator


The ScenarioGenerator class can be used as a glue to parametrize and generate connected OpenSCENARIO and OpenDRIVE xmls, for large scale, parametrized simulations (In the OpenSCENARIO standard since V1.1.0, this is included in the standard).

To utilize this, let your Scenario class inherit ScenarioGenerator and initalize it.

Some options can be used to parameterize your Scenario:

- **Dict containing lists**: let self.parameters be a dict containing lists. This in turn will yield all permutations of the inputs (__WARNING:__ this grows quickly, so be careful).

  Example: `self.parameters = {'road_curvature': [0.001, 0.002], 'speed': [10, 20, 30]}`

  This will generate 6 scenarios (2 curvatures × 3 speeds):

  | Scenario | road_curvature | speed |
  |----------|----------------|-------|
  | 1        | 0.001          | 10    |
  | 2        | 0.001          | 20    |
  | 3        | 0.001          | 30    |
  | 4        | 0.002          | 10    |
  | 5        | 0.002          | 20    |
  | 6        | 0.002          | 30    |

- **List of dicts**: let self.parameters be a list of dicts (same structure in each element). This will yield a scenario for each entry in the list.

  Example: `self.parameters = [{'road_curvature': 0.001, 'speed': 10}, {'road_curvature': 0.002, 'speed': 20}]`

  This will generate 2 scenarios:

  | Scenario | road_curvature | speed |
  |----------|----------------|-------|
  | 1        | 0.001          | 10    |
  | 2        | 0.002          | 20    |

- **List of dicts with expand_permutations**: let self.parameters be a list of dicts, and use self.expand_permutations to add parameter sweeps on top of the fixed sets.

  Example:
  ```python
  self.parameters = [
      {'road_curvature': 0.001, 'speed': 10},
      {'road_curvature': 0.002, 'speed': 20}
  ]
  self.expand_permutations = [
      {'initial_distance': [40, 50, 60], 'line_length': [100, 200]}
  ]
  ```

  This will generate 12 scenarios (2 base scenarios × 3 distances × 2 lengths):

  | Scenario | road_curvature | speed | initial_distance | line_length |
  |----------|----------------|-------|------------------|-------------|
  | 1        | 0.001          | 10    | 40               | 100         |
  | 2        | 0.001          | 10    | 40               | 200         |
  | 3        | 0.001          | 10    | 50               | 100         |
  | 4        | 0.001          | 10    | 50               | 200         |
  | 5        | 0.001          | 10    | 60               | 100         |
  | 6        | 0.001          | 10    | 60               | 200         |
  | 7        | 0.002          | 20    | 40               | 100         |
  | 8        | 0.002          | 20    | 40               | 200         |
  | 9        | 0.002          | 20    | 50               | 100         |
  | 10       | 0.002          | 20    | 50               | 200         |
  | 11       | 0.002          | 20    | 60               | 100         |
  | 12       | 0.002          | 20    | 60               | 200         |

Then implement the road and/or the scenario methods where the road should return an xodr.OpenDrive object, and the scenario method should return a xosc.Scenario object.
To connect the scenario and the generated road, create the RoadNetwork object in the scenario as: xosc.RoadNetwork(self.road_file).

Finally the *generate* method can be used to generate all permutations of the defined parameters.

### Useful ScenarioGenerator attributes
In the init of the Scenario, some of the attributes of the ScenarioGenerator can be set.

- *generate_all_road*: a boolean that will determine if one road per scenario should be generated, or that only unique roads will be created.

- *naming*: This will give the resulting generated .xmls different naming

    - 'numerical' - will give the scenarios a name with an increasing index for each generated permutation

    - 'parameter' - will give the parameters and their value in the filename (this will endup in very long names if alot of parameters are used)

    - 'parameter_no_lists' - will give parameter and their value, except if the value is a list, then an integrer will be set instead (like numerical)

    - 'user_defined' - will enable *naming_function* to be used
- *number_of_parallel_writings*: an integrer that will tell how many parallel processes should be used to write the xml files.

- *naming_function*: an optional callable (input a dict output a string) will provide the an interface for the user to define its own naming of files.

# Useful Links
Useful links related to scenariogeneration

- [API documentation](scenariogeneration/index.html)

- [Exampels](examples/index.html)

- [release notes](https://github.com/pyoscx/scenariogeneration/blob/main/release_notes.md)

- [github](https://github.com/pyoscx/scenariogeneration)

- [pypi](https://pypi.org/project/scenariogeneration/)

Useful links for related projects and other information

- [ASAM](https://www.asam.net)

- [esmini](https://github.com/esmini/esmini)

- [pyclothoids](https://github.com/phillipd94/pyclothoids)

- [blender scenariogenerator](https://github.com/johschmitz/blender-driving-scenario-creator)
