from glob import glob
from setuptools import setup

setup(
    name="maddi",
    version="0.1.0",
    packages=["maddi"],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/maddi"]),
        ("share/maddi", ["package.xml"]),
        ("share/maddi/launch", glob("launch/*.py")),
        ("share/maddi/data", glob("data/*.geojson") + glob("data/*.json")),
        ("share/maddi/data/meshes", glob("data/meshes/*.obj")),
        ("share/maddi/config", glob("config/*")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="Akram Hssaine",
    maintainer_email="akramhssaine@gmail.com",
    license="MIT",
    entry_points={"console_scripts": [
        "drone_agent = maddi.drone_agent_one_drone_one_job:main",
        "coordinator = maddi.coordinator_the_boss:main",
        "worldgen = maddi.worldgen_lets_build_a_world:main",
    ]},
)
