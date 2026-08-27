Look at the YAML file '/home/alan/projects/imas-interfaces/tmp/ASCOT_tmp.yaml',
but ignore any other YAML files in both that repository and this repository.
Create a similar YAML file for the simulation code of this repository that
lists the input and output IDS paths of the IMAS-related executables. Name this
YAML file 'EFIT_claude.yaml' and place it in the top of this repository.

Verify the syntax of the YAML file using the python script
'/home/alan/projects/imas-interfaces/src/imas_interfaces/validate.py' and solve
any issues with the YAML file. Use for example these code lines

```bash
source /home/alan/projects/imas-interfaces/.venv/bin/activate
imas-interfaces validate EFIT_claude.yaml
```
