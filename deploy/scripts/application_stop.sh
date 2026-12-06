#!/bin/bash
# don't fail the first deployment when the service doesn't exist yet
systemctl stop telegram-crawler.service || true
