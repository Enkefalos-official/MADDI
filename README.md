# MADDI

An autonomous drone swarm for search and rescue after earthquakes.

On September 2023 an earthquake hit Al Haouz in Morocco. Villages on mountain roads were cut off and rescuers often did not know which buildings had people under them. A few drones flying over a village can tell them where to dig first.

MADDI splits a disaster area between several drones. Each drone searches its section from above and reports the positions of people it finds. If a drone goes down the others take over its area and finish the search.

A working rescue swarm needs five things.

Swarm planning. Split the area into lanes. Assign them to drones. Reassign when one fails. Done in simulation.

Person detection. Find survivors from the air. Including next to rubble. Right now it is a probability model. Not yet tested with a real detector like YOLOv8 on aerial rescue photos.

The drone itself. A quadcopter that carries a camera. A thermal sensor. A compute board and a first aid drop box. Designed with off the shelf parts. Not built yet.

Communication. Drones talk to each other and to a ground station. In the simulation the radio is perfect. Real earthquakes knock out networks so the drones need mesh radios and the ability to keep searching when the link drops.

Legal authorization. In Morocco only companies and public bodies can fly drones commercially. No authorization yet. Any real flight needs a partner with a permit.

This repo is the simulation. It generates a map. Either a random village or the real building layout of Washington University's Danforth Campus from Overture Maps. It flies the drones in Gazebo with ROS 2 and logs coverage and survivors found over time.

On the whole campus with six drones the area is fully searched in about twelve minutes. When one drone fails mid mission. Coverage drops but the others take over its lanes and bring it back to full coverage in about two extra minutes. About seven in ten people are located. The ones near rubble are harder to spot from higher up.

The rescue scene in the video where a drone descends and drops a kit is scripted for the film. The search. The failure and the lane takeover are not.

Limits. The detector is a probability not a real vision model. No PX4 autopilot yet. Flat terrain. No wind. No battery model. Perfect radio.

MIT license.
