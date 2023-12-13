#!/bin/bash

#give permission for everything in the express-app directory
sudo chmod -R 777 /home/ubuntu/bots/global_crawler/


sudo systemctl start global_crawler.service