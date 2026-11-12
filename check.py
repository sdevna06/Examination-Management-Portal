# Checksum helper required by the submission instructions.
# pip install checksumdir setuptools   then:  python check.py
import checksumdir

hash = checksumdir.dirhash("emp_2XfXXXXXXX")  # replace with your root folder name
print("Directory Checksum:", hash)
