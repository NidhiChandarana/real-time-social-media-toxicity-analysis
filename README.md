[![Review Assignment Due Date](https://classroom.github.com/assets/deadline-readme-button-22041afd0340ce965d47ae6ef1cefeee28c7c493a6346c4f15d667ab976d596c.svg)](https://classroom.github.com/a/8IqmWj30)

## How to run our dashboard 
Install the requirements: 
pip/pip3 install -r requirements.txt 

Then run : python/python3 app.py

Loading the graphs may take about a minute. Please keep patience and the analysis will be up.

## Screenshots

### Landing page
![Homepage view](images/landingpage.jpg)

### Sentiment Analysis
![Sentiment1 view](images/sentiment1.jpg)
![Sentiment2 view](images/sentiment2.jpg)

## Toxicity Analysis
![Toxicity1 view](images/toxicity1.jpg)
![Toxicity2 view](images/toxicity2.jpg)

## Temporal Analysis
![Temporal1 view](images/TemporalAnalysis.jpg)
![Temporal2 view](images/temporal2.jpg)

## Postgres (Timescale db) install with docker

To install start up.

```
docker pull timescale/timescaledb-ha:pg16
docker run -d --name timescaledb -p 5432:5432 -e POSTGRES_PASSWORD=testpassword timescale/timescaledb-ha:pg16
```

To access a psql shell:

`docker exec -it timescaledb psql -U postgres`

## sqlx migrations
if following the above, then you can use this as database url `DATABASE_URL=postgres://postgres:testpassword@localhost:5432/chan_crawler`

`sql database drop`

`sql database create`

`sqlx migrate add -r --source /path/you/want/migrations "some descriptive name"`

`sqlx migrate run`

`sqlx migrate revert`

## Faktory

Install from docker: `docker pull contribsys/faktory`

Run:

```
docker run -it --name faktory \
  -v ~/projects/docker-disks/faktory-data:/var/lib/faktory/db \
  -e "FAKTORY_PASSWORD=RAN" \
  -p 127.0.0.1:7419:7419 \
  -p 127.0.0.1:7420:7420 \
  contribsys/faktory:latest \
  /faktory -b :7419 -w :7420
  ```

  ## Python virtual environment

  You probably want to use virtual environments to keep evertying clean.

  `python -m venv ./env/dev`

  Activate your new environment: `source env/dev/bin/activate`

  Deactivate your environment: `deactivate`

  
## to start Faktory
First check if the container you are looking for is already listed
`sudo docker ps -a`

Check for Faktory logs after every command 
`sudo docker logs faktory`

To stop faktory
`sudo docker stop faktory`

If container already exists eg"faktory" then start the conatiner using
`sudo docker start faktory` or `sudo docker restart faktory`

else  Create a new container
`sudo docker run -it --name faktory   -v ~/projects/docker-disks/faktory-data:/var/lib/faktory/db   -e "FAKTORY_PASSWORD=password"   -p 0.0.0.0:7419:7419   -p 0.0.0.0:7420:7420   contribsys/faktory:latest   /faktory -b :7419 -w :7420`

Check for Faktory logs again
`sudo docker logs faktory`

Go to the PORTS in the window next to terminal and ctrl+click the local host link