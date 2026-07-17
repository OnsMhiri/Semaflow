Vagrant.configure("2") do |config|

  config.vm.box = "ubuntu/jammy64"

  # Use your own SSH key (same as production)
  config.ssh.insert_key = false
  config.ssh.private_key_path = ["~/.vagrant.d/insecure_private_key", "~/.ssh/id_rsa"]
  
  nodes = {
    "controlplane" => {ram: 3072, cpu: 2, ip: "192.168.50.10"},
    "worker1"      => {ram: 2048, cpu: 2, ip: "192.168.50.11"},
    "worker2"      => {ram: 2048, cpu: 2, ip: "192.168.50.12"}
  }

  nodes.each do |name, opts|
    config.vm.define name do |node|
      node.vm.hostname = name
      node.vm.network "private_network", ip: opts[:ip]
      
      # Copy your SSH public key to VMs
      node.vm.provision "file", source: "~/.ssh/id_rsa.pub", destination: "~/.ssh/authorized_keys"
      
      node.vm.provider "virtualbox" do |vb|
        vb.name = name
        vb.memory = opts[:ram]
        vb.cpus = opts[:cpu]
      end
    end
  end

end
